'use client';

import { useRef } from 'react';
import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { Add } from '@material-symbols-svg/react/w400';

export default function AddTransactionButton() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const longPressTimer = useRef<number | null>(null);
  const longPressed = useRef(false);

  if (pathname === '/login' || pathname === '/transactions/add' || pathname.endsWith('/edit')) {
    return null;
  }

  const dateParam = searchParams.get('date');
  const addHref = dateParam ? `/transactions/add?date=${dateParam}` : `/transactions/add`;

  function handlePointerDown() {
    longPressed.current = false;
    longPressTimer.current = window.setTimeout(() => {
      longPressed.current = true;
      router.push(addHref);
    }, 500);
  }

  function handlePointerUpOrCancel() {
    if (longPressTimer.current !== null) {
      window.clearTimeout(longPressTimer.current);
      longPressTimer.current = null;
    }
  }

  function handleClick() {
    if (longPressed.current) return;
    router.push(pathname === '/templates' ? addHref : '/templates');
  }

  return (
    <div
      className="
        fixed
        left-1/2
        bottom-15
        z-[60]
        -translate-x-1/2
        pointer-events-none
      "
    >
      <button
        type="button"
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUpOrCancel}
        onPointerCancel={handlePointerUpOrCancel}
        onClick={handleClick}
        aria-label="Add transaction"
        className="
          pointer-events-auto
            flex
            h-[60px]
            w-[60px]
            items-center
            justify-center
            rounded-2xl
            bg-[#2066E6]
            text-white
            shadow-[0_10px_25px_-5px_rgba(6,127,243,0.5),0_4px_10px_rgba(0,0,0,0.08)]
            transition-transform
            active:scale-90
          "
        >
          <Add size={32} color="currentColor" />
        </button>
    </div>
  );
}
