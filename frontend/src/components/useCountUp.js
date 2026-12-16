import { useEffect, useRef, useState } from 'react';

// Eases a number toward its new value so wallet changes are noticed.
export default function useCountUp(target, ms = 700) {
    const [value, setValue] = useState(target);
    const from = useRef(target);
    useEffect(() => {
        const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (reduce || from.current === target) { setValue(target); from.current = target; return undefined; }
        const start = performance.now();
        const a = from.current;
        let raf;
        const tick = (t) => {
            const p = Math.min(1, (t - start) / ms);
            const eased = 1 - Math.pow(1 - p, 3);
            setValue(Math.round(a + (target - a) * eased));
            if (p < 1) raf = requestAnimationFrame(tick);
            else from.current = target;
        };
        raf = requestAnimationFrame(tick);
        return () => cancelAnimationFrame(raf);
    }, [target, ms]);
    return value;
}
