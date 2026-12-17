# MedBro Edge Architecture: How `media.medbro.life` Works & Developer Integration Guide

This document details the architecture, request life cycle, and security properties of the Cloudflare Edge CDN proxy hosted at `https://media.medbro.life`. It also provides a **comprehensive developer integration guide** for new web clients, complete with copy-pasteable TypeScript hooks, cryptography implementations, and secure rendering pipelines.

---

## 1. Architectural Overview

At its core, `media.medbro.life` is a **Cloudflare Worker Edge Proxy** that sits between MedBro client applications and the Backblaze B2 secure cloud storage buckets.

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
    Web -->|1. Resolve Pointer & Envelope| API
    Mobile -->|1. Resolve Pointer & Envelope| API
    
    Web -->|2. Smart Chunked GET (Auth Token)| CF
    Mobile -->|2. Sequential Stream GET (Auth Token)| CF
    
    CF -->|3. Validate Token & Map Path| B2
    B2 -->|4. Return Encrypted Bytes| CF
    CF -->|5. Tunnel Ciphertext| Web
    CF -->|5. Tunnel Ciphertext| Mobile

    %% Decryption Notes
    subgraph Client-Side Memory (Zero-Knowledge Decryption)
        Web -.-|Decrypts AES-CBC / AES-GCM| WebMem[In-Memory Decrypted Blob]
        Mobile -.-|Decrypts AES-CBC / AES-GCM| MobileDisk[Temporary Encrypted-to-Decrypted Stream]
    end
```

### Key Architectural Pillars

1. **Zero-Knowledge Design (End-to-End Privacy):**
   * **The Problem:** Medical files (MRI scans, patient records) are highly sensitive.
   * **The Solution:** Files are stored in Backblaze B2 in a fully encrypted state (ciphertext). The decryption keys **never** leave the client browser/mobile device and are never shared with the Cloudflare Worker or core API.
   * **The Worker's Role:** `media.medbro.life` tunnels the raw, encrypted bytes (ciphertext) to the clients without ever being able to read or inspect the files.

2. **Credentials Protection:**
   * Direct requests to Backblaze B2 require either exposing B2 presigned URLs (which can leak account details) or exposing direct access keys.
   * `media.medbro.life` encapsulates all authentication parameters internally, securely validating client JSON Web Tokens (JWTs) before proxying requests to private B2 storage bucket endpoints.

3. **Performance Optimization (Smart Fetching):**
   * Medical files can be extremely large (e.g., 50MB+ DICOM medical bundles).
   * Direct full-file fetches on sluggish cellular connections frequently result in gateway timeouts.
   * `media.medbro.life` natively supports **Range Headers** (`bytes=X-Y`), letting clients download chunks of files in parallel or sequentially.

---

## 2. End-to-End Execution Flow

When a user or a hospital nominee requests a file, the system performs a multi-step handshake:

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client App (Web/Flutter)
    participant Worker as Cloudflare Edge Proxy (media.medbro.life)
    participant Backend as MedBro API Server
    participant B2 as Backblaze B2 Storage
    
    Note over Client, Backend: Step 1: Metadata & Cryptographic Material Resolution
    Client->>Backend: Request File Pointers (ID / Shared Session ID)
    Backend-->>Client: Return encrypted_blob pointer (e.g., B2::path) + Key Capsule (if shared)
    
    Note over Client, Worker: Step 2: Edge Delivery & Size-Sync
    Client->>Worker: HEAD /users/{userId}/{filename} (Bearer Token)
    Worker->>B2: Proxy HEAD request to Backblaze B2
    B2-->>Worker: Return File Metadata & Content-Length Header
    Worker-->>Client: Size-Sync Response (Validates true physical size)
    
    rect rgb(13, 17, 23)
        Note over Client, B2: Step 3: Chunked Downstream Loop
        Client->>Worker: GET /path (Bearer Token, Range: bytes=X-Y)
        Worker->>B2: Fetch encrypted byte range from B2
        B2-->>Worker: Encrypted Chunk Bytes
        Worker-->>Client: Stream Chunk to Client
    end
    
    Note over Client: Step 4: Zero-Knowledge Decryption & Memory Render
    Client->>Client: Decrypt envelope capsule (if shared) to resolve the Vault Key
    Client->>Client: Decrypt ciphertext in-memory using WebCrypto (AES-CBC / AES-GCM)
    Client->>Client: Convert raw bytes to Blob and create temporary URL (createObjectURL)
    Client->>Client: Render in Secure Viewer (SecurePDFViewer / DicomViewer)
    Client->>Client: Close viewer & Revoke temporary URL (Garbage Collection clears RAM)
```

---

## 3. Web Client Developer Integration Guide

Integrating `media.medbro.life` with a new web client (React / Next.js / TypeScript) involves 4 core pillars:
1. **Network Layer:** Fetching encrypted file data in optimized chunks.
2. **Web Worker Layer:** Decrypting large binary buffers in a background thread to prevent UI freezing.
3. **Cryptography Layer:** Importing AES keys and executing WebCrypto APIs.
4. **Rendering & Memory Management Layer:** Presenting the decrypted bytes securely and cleaning up buffers.

---

### Phase A: Network Streaming Hook (`useStreaming.ts`)

Create this custom React hook to manage chunked, parallel fetching from `media.medbro.life` using browser `Range` headers. This prevents timeout errors and memory bloat on heavy files.

```typescript
import { useState, useCallback } from 'react';

// Files >= 5MB are fetched in parallel chunks to bypass edge timeouts
const CHUNK_THRESHOLD = 5 * 1024 * 1024;
const CHUNK_SIZE = 8 * 1024 * 1024; // 8MB per chunk is optimal for speed/RAM
const MAX_PARALLEL_FETCHES = 6;     // Cap parallel fetches to prevent browser stalling

export const useStreaming = (baseUrl: string = "https://media.medbro.life") => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** 1. HEAD request to determine true physical size on the edge (Size-Sync) */
  const resolveFileSize = useCallback(async (
    fileKey: string,
    token: string,
    hint?: number
  ): Promise<number> => {
    try {
      const res = await fetch(`${baseUrl}${fileKey}`, {
        method: 'HEAD',
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (res.ok) {
        const serverSize = parseInt(res.headers.get('Content-Length') || '0', 10);
        if (serverSize > 0) return serverSize;
      }
    } catch {
      console.warn('[Streaming] HEAD failed, falling back to suggested metadata size.');
    }
    return hint ?? 0;
  }, [baseUrl]);

  /** 2. Fetches a specific byte-range slice */
  const fetchChunk = useCallback(async (
    fileKey: string,
    token: string,
    start: number,
    end: number,
    index: number
  ): Promise<{ index: number; chunk: Uint8Array }> => {
    const res = await fetch(`${baseUrl}${fileKey}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Range': `bytes=${start}-${end}`,
      },
    });
    if (!res.ok && res.status !== 206) {
      throw new Error(`Chunk [${start}-${end}] fetch failed.`);
    }
    return { index, chunk: new Uint8Array(await res.arrayBuffer()) };
  }, [baseUrl]);

  /** 3. Parallel Chunk Fetcher with Browser Congestion Management */
  const fetchMediaInChunks = useCallback(async (
    fileKey: string,
    token: string,
    fileSize: number,
    onProgress?: (loaded: number, total: number) => void
  ): Promise<Uint8Array> => {
    // Generate ranges up-front
    const ranges: Array<{ start: number; end: number; index: number }> = [];
    for (let offset = 0; offset < fileSize; offset += CHUNK_SIZE) {
      ranges.push({
        start: offset,
        end: Math.min(offset + CHUNK_SIZE - 1, fileSize - 1),
        index: ranges.length,
      });
    }

    const ordered = new Array<Uint8Array>(ranges.length);
    let loaded = 0;

    // Run parallel batches respect browser limit
    for (let i = 0; i < ranges.length; i += MAX_PARALLEL_FETCHES) {
      const batch = ranges.slice(i, i + MAX_PARALLEL_FETCHES);
      const results = await Promise.all(
        batch.map(({ start, end, index }) => fetchChunk(fileKey, token, start, end, index))
      );

      for (const { index, chunk } of results) {
        ordered[index] = chunk;
        loaded += chunk.length;
        onProgress?.(Math.min(loaded, fileSize), fileSize);
      }
    }

    // Assemble slices into pre-allocated buffer
    const finalBuffer = new Uint8Array(fileSize);
    let offset = 0;
    for (const chunk of ordered) {
      finalBuffer.set(chunk, offset);
      offset += chunk.length;
    }
    return finalBuffer;
  }, [fetchChunk]);

  /** 4. Main Streaming Entrypoint */
  const fetchMedia = useCallback(async (
    fileKey: string,
    token: string,
    suggestedSize?: number,
    onProgress?: (loaded: number, total: number) => void
  ): Promise<Uint8Array> => {
    setLoading(true);
    setError(null);

    try {
      const fileSize = await resolveFileSize(fileKey, token, suggestedSize);

      if (fileSize > CHUNK_THRESHOLD) {
        return await fetchMediaInChunks(fileKey, token, fileSize, onProgress);
      }

      // Small file single download path
      const res = await fetch(`${baseUrl}${fileKey}`, {
        headers: { 'Authorization': `Bearer ${token}` },
      });
      if (!res.ok) throw new Error('Single fetch retrieval failed.');
      
      const buffer = await res.arrayBuffer();
      onProgress?.(buffer.byteLength, buffer.byteLength);
      return new Uint8Array(buffer);

    } catch (err: any) {
      setError(err.message ?? 'Streaming error.');
      throw err;
    } finally {
      setLoading(false);
    }
  }, [baseUrl, resolveFileSize, fetchMediaInChunks]);

  return { fetchMedia, loading, error };
};
```

---

### Phase B: Cryptography Service (`medbro-encryption.ts`)

This utility handles zero-knowledge AES-CBC and AES-GCM decryption in compliance with MedBro standards. It parses standard pointers containing cryptographic metadata tags and leverages caching to save CPU cycles.

```typescript
const KEY_CACHE = new Map<string, CryptoKey>();

/** Get or import CryptoKey into fast in-memory cache */
async function getCachedKey(keyRaw: Uint8Array, algorithm: string, usages: KeyUsage[]): Promise<CryptoKey> {
  const cacheKey = `${algorithm}:${keyRaw.slice(0, 4).join(',')}:${keyRaw.length}`;
  if (KEY_CACHE.has(cacheKey)) return KEY_CACHE.get(cacheKey)!;

  const imported = await window.crypto.subtle.importKey(
    "raw", keyRaw, { name: algorithm }, false, usages
  );
  KEY_CACHE.set(cacheKey, imported);
  return imported;
}

/** Robust Base64 decoder utility */
export function decodeBase64(base64: string): Uint8Array {
  const binary = atob(base64.trim().replace(/\s/g, '').replace(/-/g, '+').replace(/_/g, '/'));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes;
}

/** Constant-time comparison for MAC verify */
function verifyMac(computed: Uint8Array, stored: Uint8Array): boolean {
  if (computed.length !== stored.length) return false;
  let diff = 0;
  for (let i = 0; i < computed.length; i++) {
    diff |= (computed[i] ^ stored[i]);
  }
  return diff === 0;
}

/** 1. AES-CBC Decryption (Standard User Files) */
export async function decryptFile(
  encryptedInput: Uint8Array,
  vaultKeyRaw: Uint8Array
): Promise<Uint8Array> {
  if (encryptedInput.length < 48) {
    throw new Error("Invalid cipher packet length. Packet is too short.");
  }

  // Layout: [IV 16 bytes] [Cipher N bytes] [MAC 32 bytes]
  const iv = encryptedInput.subarray(0, 16);
  const storedMac = encryptedInput.subarray(encryptedInput.length - 32);
  const ciphertext = encryptedInput.subarray(16, encryptedInput.length - 32);

  // Recompute Integrity Check: SHA-256(vaultKey || ciphertext)
  const macInput = new Uint8Array(vaultKeyRaw.length + ciphertext.length);
  macInput.set(vaultKeyRaw);
  macInput.set(ciphertext, vaultKeyRaw.length);
  const computedMac = new Uint8Array(await window.crypto.subtle.digest('SHA-256', macInput));

  if (!verifyMac(computedMac, storedMac)) {
    throw new Error("Integrity violation! Ciphertext has been modified (MAC mismatch).");
  }

  const aesKey = await getCachedKey(vaultKeyRaw, 'AES-CBC', ['decrypt']);
  const decrypted = await window.crypto.subtle.decrypt(
    { name: 'AES-CBC', iv },
    aesKey,
    ciphertext
  );

  return new Uint8Array(decrypted);
}

/** 2. AES-GCM Decryption (Hospital/Nominee Uploads) */
export async function decryptFileGCM(
  ciphertext: Uint8Array,
  iv: Uint8Array,
  keyRaw: Uint8Array
): Promise<Uint8Array> {
  const aesKey = await getCachedKey(keyRaw, 'AES-GCM', ['decrypt']);
  const decrypted = await window.crypto.subtle.decrypt(
    { name: 'AES-GCM', iv, tagLength: 128 },
    aesKey,
    ciphertext
  );
  return new Uint8Array(decrypted);
}
```

---

### Phase C: Background Thread Performance (`decryption.worker.ts`)

For files larger than **2MB** (e.g., DICOM folders, PDFs, medical imaging), performing decryption on the main thread will lock up the rendering frames, causing the webpage to freeze. Offload decryption to a standard Web Worker.

#### 1. Worker Implementation (`decryption.worker.ts`)
```typescript
self.onmessage = async (e: MessageEvent) => {
  const { encryptedContent, vaultKey } = e.data;

  try {
    const rawBytes = new Uint8Array(encryptedContent);
    const vaultKeyRaw = new Uint8Array(vaultKey);

    // Extraction
    const iv = rawBytes.subarray(0, 16);
    const ciphertext = rawBytes.subarray(16, rawBytes.length - 32);

    // In a worker, import key and decrypt
    const key = await crypto.subtle.importKey(
      'raw', vaultKeyRaw, { name: 'AES-CBC' }, false, ['decrypt']
    );
    const decrypted = await crypto.subtle.decrypt(
      { name: 'AES-CBC', iv },
      key,
      ciphertext
    );

    const result = new Uint8Array(decrypted);

    // Zero-Copy Transferable List (avoids copying data buffers across thread walls)
    self.postMessage({ success: true, buffer: result.buffer }, [result.buffer] as any);
  } catch (err: any) {
    self.postMessage({ success: false, error: err.message ?? "Decryption failed in worker." });
  }
};
```

#### 2. Main Thread Worker Invocation
Add this worker launcher block to your decryption utility wrapper to easily invoke the background thread:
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

---

### Phase D: Secure In-Memory Rendering & RAM Cleanup

To protect sensitive patient PHI (Protected Health Information), decrypted bytes must **never** be saved to permanent localStorage/IndexedDB or physical hard disks. They are transformed into ephemeral window Blob pointers and immediately destroyed when done.

```typescript
/** Resolves dynamic mime archetype from extensions */
function getMimeType(fileName: string): string {
  const ext = fileName.split('.').last()?.toLowerCase();
  switch (ext) {
    case 'pdf': return 'application/pdf';
    case 'dcm': return 'application/dicom';
    case 'png': return 'image/png';
    case 'jpg':
    case 'jpeg': return 'image/jpeg';
    case 'mp4': return 'video/mp4';
    default: return 'application/octet-stream';
  }
}

/** Generates highly secured ephemeral blob rendering pointers */
export function createSecureViewerUrl(decryptedBytes: Uint8Array, fileName: string): string {
  const mimeType = getMimeType(fileName);
  
  // 1. Create native Browser Blob
  const blob = new Blob([decryptedBytes], { type: mimeType });
  
  // 2. Generate short-lived Object URL
  return URL.createObjectURL(blob);
}

/** Explicitly flushes the buffer to avoid RAM leaks */
export function revokeSecureViewerUrl(blobUrl: string) {
  if (blobUrl.startsWith('blob:')) {
    URL.revokeObjectURL(blobUrl);
  }
}
```

---

## 4. End-to-End Developer Component Code Example

Below is a complete, copy-pasteable React code module detailing how a developer should stitch all elements together inside a secure document viewing screen.

```tsx
import React, { useState, useEffect } from 'react';
import { useStreaming } from '@/plugins/vault/hooks/useStreaming';
import { decryptFile, decryptFileGCM, decodeBase64 } from '@/plugins/vault/services/medbro-encryption';
import { createSecureViewerUrl, revokeSecureViewerUrl } from '@/plugins/vault/services/render-utils';

interface SecureViewerProps {
  fileKey: string;           // E.g., "/users/user_abc/brain_scan.dcm"
  fileName: string;          // E.g., "brain_scan.dcm"
  authToken: string;         // Bearer Token for media.medbro.life worker authentication
  vaultKeyBase64: string;    // Decoded master password key
  suggestedSize?: number;    // Database metadata byte count hint
  encryptionMeta?: {         // Optional GCM metadata for Hospital Records
    iv?: string;
    key?: string;
  };
  onClose: () => void;
}

export const SecureViewer: React.FC<SecureViewerProps> = ({
  fileKey,
  fileName,
  authToken,
  vaultKeyBase64,
  suggestedSize,
  encryptionMeta,
  onClose
}) => {
  const { fetchMedia, loading: fetchLoading, error: fetchError } = useStreaming();
  const [decrypting, setDecrypting] = useState(false);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [downloadProgress, setDownloadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let activeUrl: string | null = null;

    const loadAndDecrypt = async () => {
      try {
        setError(null);
        setDecrypting(true);

        // Step 1: Download from Cloudflare media.medbro.life edge Worker
        const encryptedBytes = await fetchMedia(
          fileKey,
          authToken,
          suggestedSize,
          (loaded, total) => {
            setDownloadProgress(Math.round((loaded / total) * 100));
          }
        );

        // Step 2: Decrypt Bytes (Route based on file ownership metadata)
        let decryptedBytes: Uint8Array;

        if (encryptionMeta?.iv && encryptionMeta?.key) {
          // Hospital AES-GCM Route
          const ivBytes = decodeBase64(encryptionMeta.iv);
          const aesKeyBytes = decodeBase64(encryptionMeta.key);
          decryptedBytes = await decryptFileGCM(encryptedBytes, ivBytes, aesKeyBytes);
        } else {
          // Standard User AES-CBC Route
          const vaultKeyBytes = decodeBase64(vaultKeyBase64);
          
          if (encryptedBytes.length > 2 * 1024 * 1024) {
            // Offload decryption to Web Worker for files > 2MB
            const { decryptLargeFileInWorker } = await import('@/plugins/vault/services/medbro-encryption');
            decryptedBytes = await decryptLargeFileInWorker(encryptedBytes, vaultKeyBytes);
          } else {
            decryptedBytes = await decryptFile(encryptedBytes, vaultKeyBytes);
          }
        }

        // Step 3: Create Secure ephemeral Blob pointer
        const temporaryUrl = createSecureViewerUrl(decryptedBytes, fileName);
        activeUrl = temporaryUrl;
        setBlobUrl(temporaryUrl);

      } catch (err: any) {
        console.error("Zero-Knowledge secure load pipeline failed:", err);
        setError(err.message ?? "Failed to securely render medical file.");
      } finally {
        setDecrypting(false);
      }
    };

    loadAndDecrypt();

    // 🧹 Step 4: Strict Cleanup on Component Unmount
    return () => {
      if (activeUrl) {
        revokeSecureViewerUrl(activeUrl);
        console.log("🔒 Secured viewer resources explicitly revoked and cleared from browser RAM.");
      }
    };
  }, [fileKey, authToken, vaultKeyBase64, encryptionMeta, fetchMedia, fileName, suggestedSize]);

  // Loading States
  if (fetchLoading) {
    return (
      <div className="flex flex-col items-center justify-center p-8 bg-zinc-950 text-white rounded-lg border border-zinc-800">
        <p className="mb-2 font-medium">Downloading Secure Encrypted Bytes...</p>
        <div className="w-64 h-2 bg-zinc-800 rounded overflow-hidden">
          <div className="h-full bg-emerald-500 transition-all duration-300" style={{ width: `${downloadProgress}%` }} />
        </div>
        <span className="mt-1 text-sm text-zinc-400">{downloadProgress}% resolved</span>
      </div>
    );
  }

  if (decrypting) {
    return (
      <div className="flex flex-col items-center justify-center p-8 bg-zinc-950 text-white rounded-lg border border-zinc-800">
        <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-b-2 border-emerald-500 mb-3" />
        <p className="font-medium">Deciphering Cryptographic Envelope...</p>
        <span className="text-xs text-zinc-500">Executing client-side zero-knowledge decryption</span>
      </div>
    );
  }

  if (error || fetchError) {
    return (
      <div className="p-6 bg-red-950/20 text-red-400 border border-red-900 rounded-lg">
        <h4 className="font-semibold text-lg mb-1">Secured Retrieval Failure</h4>
        <p className="text-sm mb-4">{error ?? fetchError}</p>
        <button onClick={onClose} className="px-4 py-2 bg-red-900/40 text-white rounded hover:bg-red-900/60 transition-colors">
          Close Window
        </button>
      </div>
    );
  }

  // Render file in standard/secure components
  return (
    <div className="flex flex-col h-full bg-zinc-950 border border-zinc-800 rounded-lg overflow-hidden">
      <div className="flex justify-between items-center px-4 py-2 bg-zinc-900 border-b border-zinc-800">
        <span className="font-semibold text-zinc-300 truncate max-w-xs">{fileName}</span>
        <button onClick={onClose} className="text-zinc-500 hover:text-white transition-colors text-sm">
          Close Sec-Viewer
        </button>
      </div>

      <div className="flex-1 p-4 flex items-center justify-center overflow-auto">
        {blobUrl && (
          <>
            {fileName.endsWith('.pdf') && (
              <iframe src={blobUrl} className="w-full h-[600px] border-none rounded" title="Secure PDF" />
            )}
            
            {(fileName.endsWith('.png') || fileName.endsWith('.jpg') || fileName.endsWith('.jpeg')) && (
              <img src={blobUrl} className="max-w-full max-h-[600px] object-contain rounded" alt="Secure File Viewer" />
            )}

            {fileName.endsWith('.mp4') && (
              <video src={blobUrl} controls className="max-w-full max-h-[600px] rounded" />
            )}

            {/* Custom DICOM Viewer Component for medical imaging */}
            {fileName.endsWith('.dcm') && (
              <div className="text-center p-8 bg-zinc-900 border border-zinc-800 rounded">
                <p className="text-emerald-500 font-semibold mb-2">Secure DICOM Buffer Loaded</p>
                <span className="text-xs text-zinc-500">Injecting raw stream into Cornerstone.js viewer...</span>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
```
