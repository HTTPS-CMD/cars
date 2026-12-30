import { FAQ_ITEMS, FaqList, PublicHero } from "@/features/common/public-content";

export const metadata = { title: "سؤالات متداول" };

export default function FaqPage() {
  return (
    <>
      <PublicHero title="سؤالات متداول" />
      <div className="container py-12"><FaqList items={FAQ_ITEMS} /></div>
    </>
  );
}
