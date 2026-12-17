import { Metadata } from 'next';
import DeleteAccountClient from './DeleteAccountClient';

export const metadata: Metadata = {
  title: 'Delete Account | MedBro Support',
  description: 'Learn how to securely and permanently delete your MedBro account and health records. Follow our step-by-step account erasure guide.',
  openGraph: {
    title: 'Delete Account | MedBro Support',
    description: 'Learn how to securely and permanently delete your MedBro account and health records.',
    url: 'https://medbro.life/delete-account',
    siteName: 'MedBro',
    locale: 'en_US',
    type: 'website',
  },
};

export default function DeleteAccountPage() {
  return <DeleteAccountClient />;
}