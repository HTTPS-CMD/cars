import Link from "next/link";

import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main id="main" className="grid min-h-screen place-items-center px-4 text-center">
      <div>
        <p className="text-6xl font-black text-primary">۴۰۴</p>
        <h1 className="mt-3 text-xl font-bold">صفحه مورد نظر پیدا نشد</h1>
        <p className="mt-2 text-sm text-muted-foreground">ممکن است آدرس اشتباه باشد یا صفحه حذف شده باشد.</p>
        <Button asChild className="mt-6"><Link href="/">بازگشت به صفحه اصلی</Link></Button>
      </div>
    </main>
  );
}
