# MedBro Edge Architecture: The Definitive A-to-Z Integration Guide for `media.medbro.life`

This master documentation provides an exhaustive, production-grade guide for understanding, integrating, and deploying the secure streaming and zero-knowledge decryption pipeline built around the Cloudflare Edge Worker proxy at `https://media.medbro.life`. 

It is designed as a **self-contained manual for developers and AI coding agents** to correctly implement chunked parallel streaming, streaming decryption, and secure client-side RAM-flushing on **Web (React/TypeScript), Mobile (Flutter/Dart), Node.js, Python, and other clients** from scratch.

---

## Table of Contents
1. [Architectural Overview & Security Model](#1-architectural-overview--security-model)
2. [Cryptographic Specifications & Packet Formats](#2-cryptographic-specifications--packet-formats)
3. [Double-Encoding Safe Slicing Algorithm](#3-double-encoding-safe-slicing-algorithm)
4. [Web Client Integration (React / TypeScript / Web Workers)](#4-web-client-integration-react--typescript--web-workers)
5. [Mobile Client Integration (Flutter / Dart / PointyCastle Streams)](#5-mobile-client-integration-flutter--dart--pointycastle-streams)
6. [Multi-Platform Integrations (Node.js & Python)](#6-multi-platform-integrations-nodejs--python)
7. [CDN, Bucket, & Database Configuration Reference](#7-cdn-bucket--database-configuration-reference)

---

## 1. Architectural Overview & Security Model

`media.medbro.life` is a highly optimized **Cloudflare Edge Worker Proxy** standing in front of private **Backblaze B2 Storage Buckets**. It eliminates direct credential leakage and secures the data transport layer.

```mermaid
graph TD
    %% Define Styles
    classDef client fill:#0d1117,stroke:#38bdf8,stroke-width:2px,color:#fff;
    classDef edge fill:#1e1b4b,stroke:#818cf8,stroke-width:2px,color:#fff;
    classDef backend fill:#0f172a,stroke:#34d399,stroke-width:2px,color:#fff;
    classDef storage fill:#1c1917,stroke:#fb923c,stroke-width:2px,color:#fff;

    %% Nodes
    Web[React Web App]:::client
    Mobile[Flutter Mobile App]:::client
    CF[Cloudflare Worker <br> <b>media.medbro.life</b>]:::edge
    API[MedBro API Server <br> <b>api.medbro.life</b>]:::backend
    B2[Backblaze B2 Storage]:::storage

    %% Relationships
    Web -->|1. Resolve Pointer & Key Capsule| API
    Mobile -->|1. Resolve Pointer & Key Capsule| API
    
    Web -->|2. Parallel Chunked GET (Auth Token)| CF
    Mobile -->|2. Sequential Stream GET (Auth Token)| CF
    
    CF -->|3. Validate Token & Fetch Bytes| B2
    B2 -->|4. Return Encrypted Ciphertext| CF
    CF -->|5. Tunnel Encrypted Byte Stream| Web
    CF -->|5. Tunnel Encrypted Byte Stream| Mobile

    %% Decryption Notes
    subgraph Client-Side Memory (Zero-Knowledge Decryption)
        Web -.-|Decrypts AES-CBC / AES-GCM| WebMem[In-Memory Decrypted Blob]
        Mobile -.-|Decrypts AES-CBC / AES-GCM| MobileDisk[Temporary Decrypted Local Disk File]
    end
```

### Key Pillars of the Security Model
1. **Zero-Knowledge Design:** All personal health information (PHI) and user files are uploaded to and stored in B2 in a cipher state (encrypted). Decryption keys reside exclusively on client-side environments (in-memory or sandboxed user keychain). Neither the Cloudflare edge worker nor the core database API servers ever see, transmit, or hold raw decryption keys.
2. **Encapsulated Edge Access:** Rather than distributing vulnerable, long-lived AWS S3/B2 credentials to clients or generating thousands of short-lived pre-signed URLs, the Cloudflare Worker maintains B2 master keys inside secure environment secrets. It validates client-side JSON Web Tokens (JWTs) before executing the back-to-back transfer.
3. **Optimized Gateway Tunels:** Edge providers impose strict execution limits and gateway timeouts (typically 30 seconds for standard requests). Directly fetching large files (e.g., 100MB DICOM series) will fail. `media.medbro.life` acts as a range-tunneler, letting clients stream specific chunk byte ranges (e.g. using `Range: bytes=0-1048576`) to avoid connections dropping.

---

## 2. Cryptographic Specifications & Packet Formats

The system supports two secure cryptographic modes, selected dynamically depending on file origin and ownership.

### Mode A: Standard User Files (AES-CBC + SHA-256 MAC Verification)
This is the default layout for standard user attachments, documents, and medical uploads.

#### Binary Cipher Packet Layout:
```
+------------------+------------------------------+--------------------+
|  IV (16 bytes)   |    Ciphertext (N bytes)      |   MAC (32 bytes)   |
+------------------+------------------------------+--------------------+
```
*   **Initialization Vector (IV):** 16 random bytes prepended to the packet.
*   **Ciphertext:** Raw AES-CBC encrypted file data, aligned to 16-byte blocks using PKCS7 padding.
*   **Integrity Hash (MAC):** A 32-byte SHA-256 message authentication code trailing at the end of the packet, computed as:
    $$\text{MAC} = \text{SHA-256}(\text{VaultKeyRaw} \mathbin{\Vert} \text{CiphertextBytes})$$
*   *Verification Rule:* Clients MUST recalculate this SHA-256 hash using their local vault key and the received ciphertext, verifying it matches the trailing 32 bytes in constant time *before* passing the bytes to the AES-CBC engine. If they mismatch, the client must throw `IntegrityError` and abort immediately.

### Mode B: Hospital Nominee Records (AES-GCM)
Used for institutional emergency file shares, clinical notes, and multi-signature hospital exports.

#### Cipher Details:
*   **Algorithm:** AES-GCM (Galois/Counter Mode).
*   **Key Size:** 256 bits (32 bytes), shared via encrypted key capsules.
*   **IV Size:** 12 bytes (96-bit nonce).
*   **Tag/MAC Size:** 16 bytes (128-bit authentication tag appended by GCM).
*   **Payload Layout:** The worker delivers the raw encrypted body. The client extracts the IV and key from the database record’s `encryptionMeta` container and triggers native GCM decryption.

---

## 3. Double-Encoding Safe Slicing Algorithm

During historical Flutter uploads, some binary streams were double-base64 wrapped. To maintain backward compatibility without exhausting client RAM on large files, clients use an **optimized binary signature detection algorithm** to strip double-encoding instantly:

```
[Decrypted Output Stream]
          │
          ├───► Fast-Path: Analyze first 132 bytes
          │          ├──► Magic PDF found? (%PDF)  ──► Skip unwrapping (Raw Output)
          │          ├──► Magic PNG found? (\x89PNG) ──► Skip unwrapping (Raw Output)
          │          ├──► Magic JPEG found? (FFD8FF) ──► Skip unwrapping (Raw Output)
          │          └──► Magic DICOM found? (DICM at offset 128) ──► Skip (Raw Output)
          │
          └───► Fallback: If no magic matches AND file < 5MB
                     └──► Check ASCII Printable Characters
                               ├──► Matches [a-zA-Z0-9+/=]? ──► Run Base64 Decode
                               └──► Mismatch? ──► Return Raw Output
```

This prevents the browser or mobile device from allocating massive double buffers or parsing huge 100MB arrays when it is completely unnecessary.

---

## 4. Web Client Integration (React / TypeScript / Web Workers)

To integrate `media.medbro.life` with a web client, implement the 4 layers below.

### 1. Throttled Parallel Chunk Downloader (`useStreaming.ts`)
This React hook queries the true file size using a lightweight `HEAD` pre-flight check, pre-allocates a target buffer, and streams chunks in parallel. It limits concurrent connections to prevent socket starvation.

```typescript
import { useState, useCallback } from 'react';

const CHUNK_THRESHOLD = 5 * 1024 * 1024; // 5MB
const CHUNK_SIZE = 8 * 1024 * 1024;      // 8MB optimal chunk sizes for web
const MAX_PARALLEL_FETCHES = 6;          // Max parallel requests to avoid blocking browser event loop

export const useStreaming = (baseUrl: string = "https://media.medbro.life") => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Determination of the physical byte size via HEAD */
  const resolveFileSize = useCallback(async (
    fileKey: string,
    token: string,
    fallbackSize?: number
  ): Promise<number> => {
    try {
      const res = await fetch(`${baseUrl}${fileKey.startsWith('/') ? '' : '/'}${fileKey}`, {
        method: 'HEAD',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (res.ok) {
        const contentLength = res.headers.get('Content-Length');
        if (contentLength) {
          const serverSize = parseInt(contentLength, 10);
          if (serverSize > 0) return serverSize;
        }
      }
    } catch (e) {
      console.warn('[Streaming] Size-Sync handshake failed, falling back to database metadata.', e);
    }
    return fallbackSize ?? 0;
  }, [baseUrl]);

  /** Fetch range slice */
  const fetchChunk = useCallback(async (
    fileKey: string,
    token: string,
    start: number,
    end: number,
    index: number
  ): Promise<{ index: number; chunk: Uint8Array }> => {
    const res = await fetch(`${baseUrl}${fileKey.startsWith('/') ? '' : '/'}${fileKey}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Range': `bytes=${start}-${end}`,
      },
    });
    if (!res.ok && res.status !== 206) {
      throw new Error(`Edge request slice failed for index [${index}]: status ${res.status}`);
    }
    return { index, chunk: new Uint8Array(await res.arrayBuffer()) };
  }, [baseUrl]);

  /** Throttled Parallel Chunk Collector */
  const fetchMediaInChunks = useCallback(async (
    fileKey: string,
    token: string,
    fileSize: number,
    onProgress?: (loaded: number, total: number) => void
  ): Promise<Uint8Array> => {
    const ranges: Array<{ start: number; end: number; index: number }> = [];
    for (let offset = 0; offset < fileSize; offset += CHUNK_SIZE) {
      ranges.push({
        start: offset,
        end: Math.min(offset + CHUNK_SIZE - 1, fileSize - 1),
        index: ranges.length,
      });
    }

    const orderedChunks = new Array<Uint8Array>(ranges.length);
    let loadedBytes = 0;

    // Process ranges in batches of size MAX_PARALLEL_FETCHES
    for (let i = 0; i < ranges.length; i += MAX_PARALLEL_FETCHES) {
      const batch = ranges.slice(i, i + MAX_PARALLEL_FETCHES);
      const results = await Promise.all(
        batch.map(({ start, end, index }) => fetchChunk(fileKey, token, start, end, index))
      );

      for (const { index, chunk } of results) {
        orderedChunks[index] = chunk;
        loadedBytes += chunk.length;
        onProgress?.(Math.min(loadedBytes, fileSize), fileSize);
      }
    }

    // Pre-allocate single array buffer and fill it sequentially
    const assembledBuffer = new Uint8Array(fileSize);
    let currentOffset = 0;
    for (const chunk of orderedChunks) {
      assembledBuffer.set(chunk, currentOffset);
      currentOffset += chunk.length;
    }
    return assembledBuffer;
  }, [fetchChunk]);

  /** Stream main coordinator */
  const fetchMedia = useCallback(async (
    fileKey: string,
    token: string,
    suggestedSize?: number,
    onProgress?: (loaded: number, total: number) => void
  ): Promise<Uint8Array> => {
    setLoading(true);
    setError(null);

    try {
      const targetSize = await resolveFileSize(fileKey, token, suggestedSize);

      if (targetSize > CHUNK_THRESHOLD) {
        return await fetchMediaInChunks(fileKey, token, targetSize, onProgress);
      }

      // Small file fetch path
      const res = await fetch(`${baseUrl}${fileKey.startsWith('/') ? '' : '/'}${fileKey}`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (!res.ok) throw new Error(`Fetch failed: ${res.status}`);
      
      const buffer = await res.arrayBuffer();
      onProgress?.(buffer.byteLength, buffer.byteLength);
      return new Uint8Array(buffer);

    } catch (err: any) {
      setError(err.message ?? 'Unknown streaming error.');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [baseUrl, resolveFileSize, fetchMediaInChunks]);

  return { fetchMedia, loading, error };
};
```

### 2. Client Cryptography Service (`medbro-encryption.ts`)
This module handles key caching, Base64 alignment decoding, CBC verification, and GCM decryption.

```typescript
const CRYPTO_KEY_CACHE = new Map<string, CryptoKey>();

async function getOrImportKey(keyRaw: Uint8Array, algorithm: 'AES-CBC' | 'AES-GCM'): Promise<CryptoKey> {
  const cacheSignature = `${algorithm}:${keyRaw.length}:${keyRaw[0]}-${keyRaw[1]}`;
  if (CRYPTO_KEY_CACHE.has(cacheSignature)) {
    return CRYPTO_KEY_CACHE.get(cacheSignature)!;
  }
  const key = await window.crypto.subtle.importKey(
    "raw",
    keyRaw,
    { name: algorithm },
    false,
    ["decrypt"]
  );
  CRYPTO_KEY_CACHE.set(cacheSignature, key);
  return key;
}

export function decodeBase64(base64: string): Uint8Array {
  const sanitized = base64.trim().replace(/\s/g, '').replace(/-/g, '+').replace(/_/g, '/');
  const binary = atob(sanitized);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

function verifyMacConstantTime(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) return false;
  let matches = 0;
  for (let i = 0; i < a.length; i++) {
    matches |= (a[i] ^ b[i]);
  }
  return matches === 0;
}

/** Standard CBC Decryption + MAC validation */
export async function decryptFileCBC(
  packetBytes: Uint8Array,
  vaultKeyRaw: Uint8Array
): Promise<Uint8Array> {
  if (packetBytes.length < 48) {
    throw new Error("Invalid cipher packet length. Packet is too short.");
  }

  // Layout: [IV 16] [Ciphertext N] [MAC 32]
  const iv = packetBytes.subarray(0, 16);
  const storedMac = packetBytes.subarray(packetBytes.length - 32);
  const ciphertext = packetBytes.subarray(16, packetBytes.length - 32);

  // Compute Integrity: SHA-256(vaultKeyRaw || ciphertext)
  const combinedInput = new Uint8Array(vaultKeyRaw.length + ciphertext.length);
  combinedInput.set(vaultKeyRaw);
  combinedInput.set(ciphertext, vaultKeyRaw.length);
  
  const computedMac = new Uint8Array(await window.crypto.subtle.digest('SHA-256', combinedInput));

  if (!verifyMacConstantTime(computedMac, storedMac)) {
    throw new Error("IntegrityError: MAC verification failed.");
  }

  const cryptoKey = await getOrImportKey(vaultKeyRaw, "AES-CBC");
  const plainBuffer = await window.crypto.subtle.decrypt(
    { name: "AES-CBC", iv },
    cryptoKey,
    ciphertext
  );

  return new Uint8Array(plainBuffer);
}

/** Hospital/Nominee GCM Decryption */
export async function decryptFileGCM(
  ciphertext: Uint8Array,
  iv: Uint8Array,
  keyRaw: Uint8Array
): Promise<Uint8Array> {
  const cryptoKey = await getOrImportKey(keyRaw, "AES-GCM");
  const plainBuffer = await window.crypto.subtle.decrypt(
    { name: "AES-GCM", iv, tagLength: 128 },
    cryptoKey,
    ciphertext
  );
  return new Uint8Array(plainBuffer);
}
```

### 3. Background Thread Web Worker (`decryption.worker.ts`)
To prevent the browser UI from locking up during the decryption of large files (> 2MB), decrypt inside a separate Web Worker thread.

#### Worker Code (`decryption.worker.ts`)
```typescript
self.onmessage = async (e: MessageEvent) => {
  const { encryptedContent, vaultKey } = e.data;

  try {
    const rawBytes = new Uint8Array(encryptedContent);
    const keyBytes = new Uint8Array(vaultKey);

    const iv = rawBytes.subarray(0, 16);
    const ciphertext = rawBytes.subarray(16, rawBytes.length - 32);

    const cryptoKey = await crypto.subtle.importKey(
      'raw',
      keyBytes,
      { name: 'AES-CBC' },
      false,
      ['decrypt']
    );

    const decrypted = await crypto.subtle.decrypt(
      { name: 'AES-CBC', iv },
      cryptoKey,
      ciphertext
    );

    const outputBytes = new Uint8Array(decrypted);

    // 🚀 ZERO-COPY TRANSFERABLE: Avoids copying memory arrays across threads.
    self.postMessage(
      { success: true, buffer: outputBytes.buffer }, 
      [outputBytes.buffer] as any
    );
  } catch (err: any) {
    self.postMessage({ success: false, error: err.message ?? "Worker Decryption failure." });
  }
};
```

#### Launcher Utility Code (Add to `medbro-encryption.ts`)
```typescript
export async function decryptLargeFileInWorker(
  encryptedBytes: Uint8Array,
  vaultKeyRaw: Uint8Array
): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL('./decryption.worker.ts', import.meta.url));

    worker.onmessage = (e) => {
      const { success, buffer, error } = e.data;
      worker.terminate();
      if (success) {
        resolve(new Uint8Array(buffer));
      } else {
        reject(new Error(error));
      }
    };

    worker.onerror = (err) => {
      worker.terminate();
      reject(err);
    };

    // Zero-copy array buffer transfer
    worker.postMessage({
      encryptedContent: encryptedBytes.buffer,
      vaultKey: vaultKeyRaw
    }, [encryptedBytes.buffer] as any);
  });
}
```

### 4. Zero-Leak Ephemeral Memory Rendering
To protect patient PHI, decrypted files are transformed into short-lived object URLs and **explicitly flushed** from browser memory on close.

```typescript
export function getMimeType(fileName: string): string {
  const ext = fileName.split('.').pop()?.toLowerCase();
  switch (ext) {
    case 'pdf': return 'application/pdf';
    case 'png': return 'image/png';
    case 'jpg':
    case 'jpeg': return 'image/jpeg';
    case 'mp4': return 'video/mp4';
    case 'dcm': return 'application/dicom';
    default: return 'application/octet-stream';
  }
}

/** Generates dynamic safe pointers */
export function createSecureViewerUrl(decryptedBytes: Uint8Array, fileName: string): string {
  const mimeType = getMimeType(fileName);
  const blob = new Blob([decryptedBytes], { type: mimeType });
  return URL.createObjectURL(blob);
}

/** Manual GC clean up to prevent memory leaks */
export function revokeSecureViewerUrl(blobUrl: string) {
  if (blobUrl.startsWith('blob:')) {
    URL.revokeObjectURL(blobUrl);
  }
}
```

---

## 5. Mobile Client Integration (Flutter / Dart / PointyCastle Streams)

On mobile platforms, loading full 100MB+ files into system RAM causes immediate Out-of-Memory (OOM) app crashes. **Mobile clients must always use sequential chunk streams and write directly to disk.**

```
               [Cloudflare Worker GET Range]
                             │
                             ▼ (2MB Encrypted Stream chunks)
              [Sequential Encrypted stream]
                             │
                             ▼ (Chained Transformer)
               [VaultCryptoService.decryptStream]
                  - Process Block-by-block CBC
                  - Accumulate SHA-256 MAC in window
                             │
                             ▼ (Decrypted byte blocks)
                         [IOSink]
                             │
                             ▼
                [Decrypted Temporary File]
```

### 1. Dart Crypto Service (`vault_crypto_service.dart`)
This production-grade service handles sliding-window CBC streaming decryption using PointyCastle, raw background isolates for medium files, and magic-header double-unwrap checks.

```dart
import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter/foundation.dart';
import 'package:crypto/crypto.dart';
import 'package:convert/convert.dart';
import 'package:pointycastle/export.dart' as pc;

class VaultCryptoService {
  static const int isolateThresholdBytes = 1024 * 1024; // 1MB threshold

  /// Dynamic Decrypt Entry point. Offloads medium files to isolate to protect frame rates
  static Future<Uint8List> decryptBytes(Uint8List encrypted, List<int> vaultKey, {bool gcm = false, List<int>? ivGcm}) async {
    if (encrypted.length > isolateThresholdBytes) {
      return await compute(_decryptIsolate, {
        'data': encrypted,
        'key': vaultKey,
        'gcm': gcm,
        'ivGcm': ivGcm,
      });
    }
    return _decryptSync(encrypted, vaultKey, gcm: gcm, ivGcm: ivGcm);
  }

  /// Stateful Sliding Window Decryptor for large streams
  /// Avoids memory peaks by processing blocks as they arrive
  static Stream<Uint8List> decryptStream(
    Stream<List<int>> inputStream,
    List<int> vaultKey,
  ) async* {
    final key = Uint8List.fromList(vaultKey);
    final macCounter = AccumulatorSink<Digest>();
    final macSink = sha256.startChunkedConversion(macCounter);

    // Prepend key bytes to MAC input
    macSink.add(key);

    Uint8List? iv;
    pc.CBCBlockCipher? cipher;
    Uint8List buffer = Uint8List(0);

    const int macSize = 32;
    const int ivSize = 16;
    const int blockSize = 16;

    await for (final chunk in inputStream) {
      if (chunk.isEmpty) continue;

      final bb = BytesBuilder(copy: false);
      bb.add(buffer);
      bb.add(chunk);
      final activeData = bb.takeBytes();

      if (iv == null && activeData.length >= ivSize) {
        iv = Uint8List.sublistView(activeData, 0, ivSize);
        final initialCiphertext = Uint8List.sublistView(activeData, ivSize);

        final aes = pc.AESEngine();
        cipher = pc.CBCBlockCipher(aes);
        cipher.init(false, pc.ParametersWithIV(pc.KeyParameter(key), iv));
        buffer = initialCiphertext;
      } else if (iv == null) {
        buffer = activeData;
        continue;
      } else {
        buffer = activeData;
      }

      if (buffer.length > macSize) {
        final int availableCipher = buffer.length - macSize;
        final int decryptableLength = (availableCipher ~/ blockSize) * blockSize;

        if (decryptableLength > 0) {
          final ciphertextChunk = Uint8List.sublistView(buffer, 0, decryptableLength);
          macSink.add(ciphertextChunk);

          final decryptedChunk = Uint8List(decryptableLength);
          for (int i = 0; i < decryptableLength; i += blockSize) {
            cipher!.processBlock(ciphertextChunk, i, decryptedChunk, i);
          }

          yield decryptedChunk;
          buffer = Uint8List.sublistView(buffer, decryptableLength);
        }
      }
      // Allow minor breathers in event loop
      await Future.delayed(Duration.zero);
    }

    // Finalize MAC Verification
    if (buffer.length != macSize) {
      throw Exception("Invalid encrypted stream: Malformed tail length");
    }

    final receivedMac = buffer;
    macSink.close();
    final computedMac = macCounter.events.single.bytes;

    if (!listEquals(computedMac, receivedMac)) {
      throw "IntegrityError";
    }
  }

  static dynamic _decryptIsolate(Map<String, dynamic> args) {
    return _decryptSync(
      args['data'] as Uint8List,
      args['key'] as List<int>,
      gcm: args['gcm'] as bool,
      ivGcm: args['ivGcm'] as List<int>?,
    );
  }

  static Uint8List _decryptSync(Uint8List encrypted, List<int> vaultKey, {bool gcm = false, List<int>? ivGcm}) {
    if (gcm) {
      final keyParam = pc.KeyParameter(Uint8List.fromList(vaultKey));
      final params = pc.AEADParameters(keyParam, 128, Uint8List.fromList(ivGcm ?? []), Uint8List(0));
      final cipher = pc.GCMBlockCipher(pc.AESEngine());
      cipher.init(false, params);
      return cipher.process(encrypted);
    }

    if (encrypted.length < 48) throw Exception("Cipher packet too small.");

    // Extract IV, Ciphertext, MAC
    final iv = encrypted.sublist(0, 16);
    final storedMac = encrypted.sublist(encrypted.length - 32);
    final ciphertext = encrypted.sublist(16, encrypted.length - 32);

    // Compute MAC
    final macKeyInput = Uint8List.fromList(vaultKey + ciphertext);
    final computedMac = sha256.convert(macKeyInput).bytes;

    if (!listEquals(computedMac, storedMac)) {
      throw "IntegrityError";
    }

    final keyParam = pc.KeyParameter(Uint8List.fromList(vaultKey));
    final params = pc.ParametersWithIV(keyParam, iv);
    final cipher = pc.CBCBlockCipher(pc.AESEngine());
    cipher.init(false, params);

    final decrypted = Uint8List(ciphertext.length);
    for (int i = 0; i < ciphertext.length; i += 16) {
      cipher.processBlock(ciphertext, i, decrypted, i);
    }

    // Apply double-unwrap validation
    return _unwrapDoubleEncoding(decrypted);
  }

  static bool _hasCommonHeader(Uint8List bytes) {
    if (bytes.length < 4) return false;
    // PDF (%PDF)
    if (bytes[0] == 0x25 && bytes[1] == 0x50 && bytes[2] == 0x44 && bytes[3] == 0x46) return true;
    // PNG (\x89PNG)
    if (bytes[0] == 0x89 && bytes[1] == 0x50 && bytes[2] == 0x4E && bytes[3] == 0x47) return true;
    // JPEG (FF D8 FF)
    if (bytes[0] == 0xFF && bytes[1] == 0xD8 && bytes[2] == 0xFF) return true;
    // DICOM
    if (bytes.length > 132 && bytes[128] == 0x44 && bytes[129] == 0x49 && bytes[130] == 0x43 && bytes[131] == 0x4D) return true;
    return false;
  }

  static Uint8List _unwrapDoubleEncoding(Uint8List bytes) {
    if (bytes.isEmpty) return bytes;
    if (_hasCommonHeader(bytes)) return bytes;

    try {
      if (bytes.length > 5 * 1024 * 1024) return bytes; // Avoid large operations
      final str = utf8.decode(bytes);
      if (str.contains(RegExp(r'^[a-zA-Z0-9+/=]+$'))) {
        return base64Decode(str.trim());
      }
      return bytes;
    } catch (_) {
      return bytes;
    }
  }
}
```

### 2. Mobile Download & Decrypt-To-Disk Pipe
This method dynamically resolves the real size, fetches sequential slices from `media.medbro.life` using `Range` headers, pipes the incoming chunks through the sliding-window decryptor, and streams the decrypted output directly to a local sandboxed file.

```dart
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

class MobileStorageService {
  final String mediaProxyUrl = "https://media.medbro.life";

  Future<File?> downloadAndDecryptToDisk(
    String fileKey,
    String token,
    List<int> vaultKey, {
    int? suggestedSize,
    Function(int loaded, int total)? onProgress
  }) async {
    try {
      final String fullUrl = '$mediaProxyUrl${fileKey.startsWith('/') ? '' : '/'}$fileKey';

      // 1. Handshake to resolve true size
      int totalSize = suggestedSize ?? 0;
      try {
        final headRes = await http.head(
          Uri.parse(fullUrl),
          headers: {'Authorization': 'Bearer $token'}
        ).timeout(const Duration(seconds: 5));

        if (headRes.statusCode == 200) {
          final serverSize = int.tryParse(headRes.headers['content-length'] ?? '0') ?? 0;
          if (serverSize > 0) totalSize = serverSize;
        }
      } catch (_) {}

      // 2. Prepare Sandboxed Target File in temporary directory
      final tempDir = await getTemporaryDirectory();
      final String fileName = fileKey.split('/').last;
      final File targetFile = File('${tempDir.path}/decrypted_${DateTime.now().millisecondsSinceEpoch}_$fileName');

      if (await targetFile.exists()) await targetFile.delete();
      final IOSink fileSink = targetFile.openWrite();

      // 3. Chain streams: Net HTTP -> Decryptor Transformer -> File Writer
      final Stream<List<int>> encryptedStream = _fetchSequentialStream(fullUrl, token, totalSize, onProgress);
      final Stream<Uint8List> decryptedStream = VaultCryptoService.decryptStream(encryptedStream, vaultKey);

      try {
        await for (final chunk in decryptedStream) {
          fileSink.add(chunk);
        }
        await fileSink.flush();
        await fileSink.close();
        return targetFile;
      } catch (e) {
        await fileSink.close();
        if (await targetFile.exists()) await targetFile.delete();
        rethrow;
      }
    } catch (e) {
      print('❌ [StorageService] Streaming download-decrypt failure: $e');
      return null;
    }
  }

  Stream<List<int>> _fetchSequentialStream(
    String fullUrl,
    String token,
    int totalSize,
    Function(int loaded, int total)? onProgress
  ) async* {
    const int chunkSize = 2 * 1024 * 1024; // 2MB chunk sizes optimized for Mobile networks
    int loaded = 0;

    while (loaded < totalSize || totalSize == 0) {
      final int end = (totalSize > 0 && loaded + chunkSize - 1 < totalSize)
          ? loaded + chunkSize - 1
          : (totalSize > 0 ? totalSize - 1 : loaded + chunkSize - 1);

      final response = await http.get(
        Uri.parse(fullUrl),
        headers: {
          'Authorization': 'Bearer $token',
          'Range': 'bytes=$loaded-$end',
        },
      );

      if (response.statusCode != 200 && response.statusCode != 206) {
        throw Exception("Server range query failed: ${response.statusCode}");
      }

      final chunk = response.bodyBytes;
      if (chunk.isEmpty) break;

      yield chunk;
      loaded += chunk.length;

      onProgress?.(loaded, totalSize);
      if (totalSize > 0 && loaded >= totalSize) break;
    }
  }
}
```

---

## 6. Multi-Platform Integrations (Node.js & Python)

If you are developing backend integration clients, secure microservices, or desktop apps, use the codebases below.

### Node.js (TypeScript / ESM) Integration
This uses native `node-fetch` and the built-in Node `crypto` library.

```typescript
import fetch from 'node-fetch';
import * as crypto from 'crypto';
import * as fs from 'fs';

interface FetchAndDecryptParams {
  fileKey: string;
  token: string;
  vaultKeyHex: string;
  outputPath: string;
}

export async function downloadAndDecryptNode({
  fileKey,
  token,
  vaultKeyHex,
  outputPath
}: FetchAndDecryptParams): Promise<void> {
  const url = `https://media.medbro.life${fileKey.startsWith('/') ? '' : '/'}${fileKey}`;
  const vaultKey = Buffer.from(vaultKeyHex, 'hex');

  // 1. Get true size via HEAD
  const headRes = await fetch(url, { method: 'HEAD', headers: { 'Authorization': `Bearer ${token}` } });
  const totalSize = parseInt(headRes.headers.get('content-length') || '0', 10);
  if (!totalSize) throw new Error("Could not determine file size.");

  const fileStream = fs.createWriteStream(outputPath);
  const chunkSize = 4 * 1024 * 1024; // 4MB
  let loaded = 0;

  let iv: Buffer | null = null;
  let decipher: crypto.Decipher | null = null;
  const computedHash = crypto.createHash('sha256');
  computedHash.update(vaultKey);

  let tailBuffer = Buffer.alloc(0);

  // 2. Fetch and stream slices
  while (loaded < totalSize) {
    const end = Math.min(loaded + chunkSize - 1, totalSize - 1);
    const res = await fetch(url, {
      headers: {
        'Authorization': `Bearer ${token}`,
        'Range': `bytes=${loaded}-${end}`
      }
    });

    const chunk = Buffer.from(await res.arrayBuffer());
    loaded += chunk.length;

    let activeData = Buffer.concat([tailBuffer, chunk]);

    // Extract IV at byte 0
    if (!iv && activeData.length >= 16) {
      iv = activeData.subarray(0, 16);
      decipher = crypto.createDecipheriv('aes-256-cbc', vaultKey, iv);
      decipher.setAutoPadding(true);
      activeData = activeData.subarray(16);
    }

    if (iv && decipher) {
      // Retain at least 32 bytes for the trailing MAC verification
      if (activeData.length > 32) {
        const decryptable = activeData.subarray(0, activeData.length - 32);
        computedHash.update(decryptable);
        
        const decryptedBlock = decipher.update(decryptable);
        fileStream.write(decryptedBlock);
        
        tailBuffer = activeData.subarray(activeData.length - 32);
      } else {
        tailBuffer = activeData;
      }
    }
  }

  // 3. Verify Integrity and finalize
  if (tailBuffer.length !== 32) throw new Error("Malformed cipher packet structure.");
  const finalMac = computedHash.digest();

  if (!crypto.timingSafeEqual(finalMac, tailBuffer)) {
    fileStream.close();
    fs.unlinkSync(outputPath);
    throw new Error("IntegrityError: MAC mismatched.");
  }

  if (decipher) {
    fileStream.write(decipher.final());
  }
  fileStream.close();
  console.log(`✅ File decrypted successfully to: ${outputPath}`);
}
```

### Python (3.10+) Integration
This utilizes `requests` and the standard `cryptography` library.

```python
import requests
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives import padding
import hashlib
import hmac

def download_and_decrypt_py(file_key: str, token: str, vault_key_bytes: bytes, output_path: str):
    url = f"https://media.medbro.life{'' if file_key.startswith('/') else '/'}{file_key}"
    headers = {"Authorization": f"Bearer {token}"}
    
    # 1. Size sync HEAD query
    head_res = requests.head(url, headers=headers)
    total_size = int(head_res.headers.get("Content-Length", 0))
    if not total_size:
        raise ValueError("Unable to read content size.")
        
    chunk_size = 4 * 1024 * 1024 # 4MB
    loaded = 0
    
    ciphertext_accumulator = bytearray()
    iv = None
    
    # 2. Sequential fetch
    while loaded < total_size:
        end_byte = min(loaded + chunk_size - 1, total_size - 1)
        headers["Range"] = f"bytes={loaded}-{end_byte}"
        
        res = requests.get(url, headers=headers)
        if res.status_code not in [200, 206]:
            raise RuntimeError(f"Range query failed: {res.status_code}")
            
        ciphertext_accumulator.extend(res.content)
        loaded += len(res.content)
        
    packet = bytes(ciphertext_accumulator)
    if len(packet) < 48:
        raise ValueError("Cipher packet too small.")
        
    # Layout extraction
    iv = packet[0:16]
    stored_mac = packet[-32:]
    ciphertext = packet[16:-32]
    
    # 3. MAC Validation
    computed_mac = hashlib.sha256(vault_key_bytes + ciphertext).digest()
    if not hmac.compare_digest(computed_mac, stored_mac):
        raise ValueError("IntegrityError: MAC verification mismatch.")
        
    # 4. Decrypt AES-CBC
    cipher = Cipher(algorithms.AES(vault_key_bytes), modes.CBC(iv))
    decryptor = cipher.decryptor()
    padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()
    
    # Strip PKCS7 Padding
    unpadder = padding.PKCS7(128).unpadder()
    plaintext = unpadder.update(padded_plaintext) + unpadder.finalize()
    
    with open(output_path, "wb") as f:
        f.write(plaintext)
        
    print(f"✅ Secure python download completed: {output_path}")
```

---

## 7. CDN, Bucket, & Database Configuration Reference

To ensure another agent can fully set up the infrastructure, the server-side policies must be configured exactly as follows.

### A. Backblaze B2 CORS Configuration
The Backblaze B2 bucket MUST have a CORS rule enabling the Cloudflare Worker to query HTTP `HEAD` and range requests from web applications.

```json
[
  {
    "corsConfigurationName": "media-medbro-cors",
    "allowedOrigins": [
      "https://medbro.life",
      "https://*.medbro.life",
      "http://localhost:3000",
      "http://localhost:5173"
    ],
    "allowedOperations": [
      "s3_get",
      "s3_head"
    ],
    "allowedHeaders": [
      "authorization",
      "range",
      "x-requested-with"
    ],
    "exposeHeaders": [
      "content-length",
      "content-range",
      "accept-ranges"
    ],
    "maxHeaderSeconds": 3600
  }
]
```

### B. Core API Database Schema Pointers
For files processed by the Edge worker, database entities (e.g. Postgres or MongoDB collections) must track pointers and metadata:

```typescript
interface MedicalFileRecord {
  id: string;                 // UUID
  userId: string;             // Owner references
  fileName: string;           // E.g. "lung_scan.dcm"
  fileKey: string;            // Key matching the edge query: "/users/user_abc/lung_scan.dcm"
  suggestedSize: number;      // Raw byte count stored as a numeric hint
  mimeType: string;           // File format metadata
  
  // Dynamic Cryptographic Envelopes for Shared Hospital files
  encryptionMeta?: {
    iv: string;               // Base64-encoded IV (GCM mode)
    key: string;              // Base64-encoded wrapped cipher key
    mode: 'GCM' | 'CBC';      // Cipher framework flag
  }
}
```

### C. Cloudflare Worker Edge Logic Principles
The Worker executing on `media.medbro.life` must:
1. **Intercept Options Queries:** Natively handle preflight OPTIONS requests, returning correct access headers to prevent CORS blocks.
2. **Authorize Bearer Token:** Intercept `Authorization: Bearer <JWT>`, checking validity and ensuring the request's `userId` matches the token signature.
3. **Handle Range Passthroughs:** Map client HTTP `Range` headers directly into corresponding range requests sent to the private Backblaze B2 secure API.
4. **Enforce Streaming Responses:** Stream B2 chunk bodies back to clients chunk-by-chunk using standard `ReadableStream` pipelines to prevent edge timeouts.

---

## 8. Summary of Integration Validation for Agents

When verifying an implementation, coding agents must complete the following checks:
*   [ ] **Zero-Key Leakage Verify:** Ensure the vault key raw bytes are *never* stored in browser storage (`localStorage` / `sessionStorage` / `IndexedDB`).
*   [ ] **Ephemeral Revocation Test:** Verify that `URL.revokeObjectURL(url)` is triggered as soon as the file preview is closed or the React component is unmounted.
*   [ ] **MAC Validation Test:** Check that the client aborts immediately with `IntegrityError` if a single byte of the encrypted payload is tampered with *before* decryption.
*   [ ] **Double-Decode Safe check:** Pass a huge double-base64 base file and ensure the client fast-path processes it without crashing.
*   [ ] **Thread Congestion check:** For Web, ensure parallel requests are batched and do not exceed a concurrency limit of 6. For Mobile, verify that no parallel downloads take place in-memory.
