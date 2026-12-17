import { Metadata } from 'next';
import HomeClient from './HomeClient';

export const metadata: Metadata = {
  title: 'MedBro | Digital Health Identity & Emergency Medical Vault',
  description: 'MedBro is your secure Digital Health Identity and medical documents storage vault. Access vital health records instantly in emergencies with face ID.',
  openGraph: {
    title: 'MedBro | Digital Health Identity',
    description: 'Securely store and share your medical history, prescriptions, and emergency contacts.',
    url: 'https://medbro.life',
    siteName: 'MedBro',
    images: [
      {
        url: '/icon-only.png',
        width: 800,
        height: 600,
      },
    ],
    locale: 'en_US',
    type: 'website',
  },
};

export default function HomePage() {
  return <HomeClient />;
}
