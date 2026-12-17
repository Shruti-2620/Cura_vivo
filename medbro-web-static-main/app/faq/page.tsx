import { Metadata } from 'next';
import FaqClient from './FaqClient';

export const metadata: Metadata = {
  title: 'FAQ | MedBro Help Center',
  description: 'Find answers to common questions about MedBro, our secure digital health vault, emergency protocols, data privacy, and how facial recognition is used to save lives.',
  openGraph: {
    title: 'FAQ | MedBro Help Center',
    description: 'Learn how MedBro securely stores your medical history and provides instant access during emergencies.',
    url: 'https://medbro.life/faq',
    siteName: 'MedBro',
    locale: 'en_US',
    type: 'website',
  },
};

export default function FAQ() {
  return <FaqClient />;
}