import { Metadata } from "next";
import BlogClient from "./BlogClient";

export const metadata: Metadata = {
    title: "MedBro Pulse | Insights, Security & Digital Health Blog",
    description: "Stay informed with the latest updates on digital health identities, medical data encryption, emergency systems, and patient advocacy from the MedBro team.",
    openGraph: {
        title: "MedBro Pulse | Insights, Security & Digital Health Blog",
        description: "Stay informed with the latest updates on digital health identities, medical data encryption, emergency systems, and patient advocacy from the MedBro team.",
        url: "https://medbro.life/blog",
        siteName: "MedBro",
        locale: "en_US",
        type: "website",
    },
};

export default function BlogIndex() {
    return <BlogClient />;
}
