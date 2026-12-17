import Link from "next/link";

export default function NotFound() {
  return (
    <main className="wrap py-40 text-center">
      <h1 className="display">We can&rsquo;t find that page</h1>
      <Link href="/" className="btn mt-10">Go to CURA home</Link>
    </main>
  );
}
