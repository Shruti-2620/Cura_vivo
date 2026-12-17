import { Metadata } from 'next';
import FoundersClient from './FoundersClient';

export const metadata: Metadata = {
  title: 'Meet the Founders | MedBro',
  description: 'Meet the visionaries behind MedBro who are reshaping the future of medical record accessibility and emergency health security.',
  openGraph: {
    title: 'Meet the Founders | MedBro',
    description: 'Learn about the minds driving MedBro\'s mission to save lives through instant medical data access.',
    url: 'https://medbro.life/founders',
    siteName: 'MedBro',
    locale: 'en_US',
    type: 'profile',
  },
};

export default function FoundersPage() {
  return <FoundersClient />;
}
