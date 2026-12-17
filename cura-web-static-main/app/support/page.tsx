import { Metadata } from 'next';
import SupportClient from './SupportClient';

export const metadata: Metadata = {
  title: 'Support | MedBro Help Center',
  description: 'Get support for MedBro, our secure digital health vault. Submit your issue and our specialized care team will get back to you within 24-48 hours.',
  openGraph: {
    title: 'Support | MedBro Help Center',
    description: 'Need assistance with your MedBro health vault? Submit a request and our care team will respond within 24-48 hours.',
    url: 'https://medbro.life/support',
    siteName: 'MedBro',
    locale: 'en_US',
    type: 'website',
  },
};

export default function SupportPage() {
  return <SupportClient />;
}