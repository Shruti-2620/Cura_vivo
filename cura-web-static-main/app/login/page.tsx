import { redirect } from 'next/navigation';

export default function LoginPage() {
  const redirectUrl = process.env.NEXT_PUBLIC_USER_URL || 'https://web.medbro.life/auth/login';
  redirect(redirectUrl);
}
