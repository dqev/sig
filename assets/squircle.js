(function (global) {
    "use strict";

    const EPS = 1e-9;
    const degToRad = (d) => (d * Math.PI) / 180;

    function formatNum(n) {
        const scaled = n * 1e4;
        const rounded = Math.round(scaled);
        const diff = scaled - rounded;
        if (diff > 0.4999999 || diff < -0.4999999 || !Number.isSafeInteger(rounded)) {
            return n.toFixed(4);
        }
        const neg = n < 0;
        const abs = neg ? -rounded : rounded;
        const frac = abs % 1e4;
        const whole = (abs - frac) / 1e4;
        const pad = frac < 10 ? "000" : frac < 100 ? "00" : frac < 1e3 ? "0" : "";
        return (neg ? "-" : "") + whole + "." + pad + frac;
    }

    const clean = (n) => formatNum(Object.is(n, -0) ? 0 : n);
    const negStr = (n, s) =>
        n === 0 || Number.isNaN(n) ? s : s.charCodeAt(0) === 45 ? s.slice(1) : "-" + s;

    function getCornerParams(r, s, preserve, budget) {
        if (r <= 0) {
            return { a: 0, b: 0, c: 0, d: 0, p: 0, arcSectionLength: 0, cornerRadius: 0 };
        }
        let p = (1 + s) * r;
        if (!preserve) {
            s = Math.max(0, Math.min(s, budget / r - 1));
            p = Math.min(p, budget);
        }
        const alpha = 90 * (1 - s);
        const arcLen = Math.sin(degToRad(alpha / 2)) * r * Math.SQRT2;
        const beta = (90 - alpha) / 2;
        const p3p4 = r * Math.tan(degToRad(beta / 2));
        const theta = 45 * s;
        const c = p3p4 * Math.cos(degToRad(theta));
        const d = c * Math.tan(degToRad(theta));
        let b = (p - arcLen - c - d) / 3;
        let a = 2 * b;
        if (preserve && p > budget) {
            const avail = budget - d - arcLen - c;
            const bMin = avail / 6;
            const bMax = avail - bMin;
            b = Math.min(b, bMax);
            a = avail - b;
            p = Math.min(p, budget);
        }
        return { a, b, c, d, p, arcSectionLength: arcLen, cornerRadius: r };
    }

    function buildSquircleSegments(r, s, preserve, budget) {
        const g = getCornerParams(r, s, preserve, budget);
        if (g.cornerRadius <= 0) return { p: 0, seg: () => "" };
        const ab = g.a + g.b;
        const abc = ab + g.c;
        const bc = g.b + g.c;
        const aS = formatNum(g.a);
        const abS = formatNum(ab);
        const abcS = formatNum(abc);
        const cS = formatNum(g.c);
        const bcS = formatNum(bc);
        const dS = formatNum(g.d);
        const radS = formatNum(g.cornerRadius);
        const arcS = formatNum(g.arcSectionLength);
        const v = {
            a: aS,
            an: negStr(g.a, aS),
            ab: abS,
            abn: negStr(ab, abS),
            abc: abcS,
            abcn: negStr(abc, abcS),
            c: cS,
            cn: negStr(g.c, cS),
            bc: bcS,
            bcn: negStr(bc, bcS),
            d: dS,
            dn: negStr(g.d, dS),
            r: radS,
            arc: arcS,
            arcn: "-" + arcS,
        };
        return {
            p: g.p,
            seg(dir) {
                switch (dir) {
                    case "TR":
                        return `c ${v.a} 0 ${v.ab} 0 ${v.abc} ${v.d} a ${v.r} ${v.r} 0 0 1 ${v.arc} ${v.arc} c ${v.d} ${v.c} ${v.d} ${v.bc} ${v.d} ${v.abc}`;
                    case "BR":
                        return `c 0 ${v.a} 0 ${v.ab} ${v.dn} ${v.abc} a ${v.r} ${v.r} 0 0 1 ${v.arcn} ${v.arc} c ${v.cn} ${v.d} ${v.bcn} ${v.d} ${v.abcn} ${v.d}`;
                    case "BL":
                        return `c ${v.an} 0 ${v.abn} 0 ${v.abcn} ${v.dn} a ${v.r} ${v.r} 0 0 1 ${v.arcn} ${v.arcn} c ${v.dn} ${v.cn} ${v.dn} ${v.bcn} ${v.dn} ${v.abcn}`;
                    case "TL":
                        return `c 0 ${v.an} 0 ${v.abn} ${v.d} ${v.abcn} a ${v.r} ${v.r} 0 0 1 ${v.arc} ${v.arcn} c ${v.c} ${v.dn} ${v.bc} ${v.dn} ${v.abc} ${v.dn}`;
                }
            },
        };
    }

    function buildCapsuleParams(half, s, preserve, longBudget) {
        const sCap = Math.min(s, longBudget / half - 1);
        const g = getCornerParams(half, sCap, preserve, longBudget);
        const e = g.a + g.b + g.c;
        const ax = g.p - e;
        const ay = half - g.d;
        const ab = g.a + g.b;
        const bc = g.b + g.c;
        const aS = formatNum(g.a);
        const abS = formatNum(ab);
        const eS = formatNum(e);
        const cS = formatNum(g.c);
        const bcS = formatNum(bc);
        const dS = formatNum(g.d);
        const axS = formatNum(ax);
        const ayS = formatNum(ay);
        return {
            p: g.p,
            a: aS,
            an: negStr(g.a, aS),
            ab: abS,
            abn: negStr(ab, abS),
            e: eS,
            en: negStr(e, eS),
            c: cS,
            cn: negStr(g.c, cS),
            bc: bcS,
            bcn: negStr(bc, bcS),
            d: dS,
            dn: negStr(g.d, dS),
            r: formatNum(half),
            ax: axS,
            axn: negStr(ax, axS),
            ay: ayS,
            ayn: negStr(ay, ayS),
        };
    }

    function buildAsymmetricRect(w, h, r, s, preserve) {
        const axis = (budget) => {
            const sAxis = Math.max(0, Math.min(budget / r - 1, s));
            const g = getCornerParams(r, sAxis, preserve, budget);
            const th = degToRad(45 * sAxis);
            return { a: g.a, b: g.b, p: g.p, sin: Math.sin(th), cos: Math.cos(th) };
        };
        const hx = axis(w / 2);
        const hy = axis(h / 2);
        const corner = (kx, ky, dx1, dy1, dx2, dy2) => {
            const c1 = dy1 === 0 ? hx : hy;
            const c2 = dy2 === 0 ? hx : hy;
            const cx = kx + (dx1 + dx2) * r;
            const cy = ky + (dy1 + dy2) * r;
            const a1x = cx - dx2 * r * c1.cos - dx1 * r * c1.sin;
            const a1y = cy - dy2 * r * c1.cos - dy1 * r * c1.sin;
            const a2x = cx - dx1 * r * c2.cos - dx2 * r * c2.sin;
            const a2y = cy - dy1 * r * c2.cos - dy2 * r * c2.sin;
            const sx = kx + dx1 * c1.p;
            const sy = ky + dy1 * c1.p;
            const ex = kx + dx2 * c2.p;
            const ey = ky + dy2 * c2.p;
            const hasArc = Math.hypot(a2x - a1x, a2y - a1y) > 1e-6;
            const px = hasArc ? a2x : a1x;
            const py = hasArc ? a2y : a1y;
            let seg = `L ${clean(sx)} ${clean(sy)} `;
            seg += `c ${clean(-dx1 * c1.a)} ${clean(-dy1 * c1.a)} ${clean(-dx1 * (c1.a + c1.b))} ${clean(-dy1 * (c1.a + c1.b))} ${clean(a1x - sx)} ${clean(a1y - sy)} `;
            if (hasArc) {
                seg += `a ${clean(r)} ${clean(r)} 0 0 1 ${clean(a2x - a1x)} ${clean(a2y - a1y)} `;
            }
            seg += `c ${clean(ex - dx2 * (c2.a + c2.b) - px)} ${clean(ey - dy2 * (c2.a + c2.b) - py)} ${clean(ex - dx2 * c2.a - px)} ${clean(ey - dy2 * c2.a - py)} ${clean(ex - px)} ${clean(ey - py)}`;
            return seg;
        };
        return `M ${clean(hx.p)} 0 ${corner(w, 0, -1, 0, 0, 1)} ${corner(w, h, 0, -1, -1, 0)} ${corner(0, h, 1, 0, 0, -1)} ${corner(0, 0, 0, 1, 1, 0)} Z`;
    }

    function squirclePath({
        width,
        height,
        radius,
        smoothing = 0.85,
        preserveSmoothing = true,
    }) {
        const w = Math.max(0, width);
        const h = Math.max(0, height);
        if (!w || !h) return "";
        const halfMin = Math.min(w, h) / 2;
        const r = Math.min(Math.max(0, radius), halfMin);
        const s = Math.min(Math.max(0, smoothing), 1);
        if (r <= 0) return `M 0 0 L ${w} 0 L ${w} ${h} L 0 ${h} Z`;

        if (halfMin > r + EPS && halfMin < (1 + s) * r - EPS) {
            return buildAsymmetricRect(w, h, r, s, preserveSmoothing);
        }

        const wide = w >= h;
        if (Math.abs(r - halfMin) < EPS && Math.abs(w - h) > EPS) {
            const k = buildCapsuleParams(halfMin, s, preserveSmoothing, wide ? w / 2 : h / 2);
            if (wide) {
                const capR = `c ${k.a} 0 ${k.ab} 0 ${k.e} ${k.d} a ${k.r} ${k.r} 0 0 1 ${k.ax} ${k.ay} a ${k.r} ${k.r} 0 0 1 ${k.axn} ${k.ay} c ${k.cn} ${k.d} ${k.bcn} ${k.d} ${k.en} ${k.d}`;
                const capL = `c ${k.an} 0 ${k.abn} 0 ${k.en} ${k.dn} a ${k.r} ${k.r} 0 0 1 ${k.axn} ${k.ayn} a ${k.r} ${k.r} 0 0 1 ${k.ax} ${k.ayn} c ${k.c} ${k.dn} ${k.bc} ${k.dn} ${k.e} ${k.dn}`;
                return `M ${formatNum(k.p)} 0 L ${formatNum(w - k.p)} 0 ${capR} L ${formatNum(k.p)} ${formatNum(h)} ${capL} Z`;
            }
            const capT = `c 0 ${k.an} 0 ${k.abn} ${k.d} ${k.en} a ${k.r} ${k.r} 0 0 1 ${k.ay} ${k.axn} a ${k.r} ${k.r} 0 0 1 ${k.ay} ${k.ax} c ${k.d} ${k.c} ${k.d} ${k.bc} ${k.d} ${k.e}`;
            const capB = `c 0 ${k.a} 0 ${k.ab} ${k.dn} ${k.e} a ${k.r} ${k.r} 0 0 1 ${k.ayn} ${k.ax} a ${k.r} ${k.r} 0 0 1 ${k.ayn} ${k.axn} c ${k.dn} ${k.cn} ${k.dn} ${k.bcn} ${k.dn} ${k.en}`;
            return `M 0 ${formatNum(k.p)} ${capT} L ${formatNum(w)} ${formatNum(h - k.p)} ${capB} L 0 ${formatNum(k.p)} Z`;
        }

        const c = buildSquircleSegments(r, s, preserveSmoothing, halfMin);
        return [
            `M ${formatNum(c.p)} 0`,
            `L ${formatNum(w - c.p)} 0 ${c.seg("TR")}`,
            `L ${formatNum(w)} ${formatNum(h - c.p)} ${c.seg("BR")}`,
            `L ${formatNum(c.p)} ${formatNum(h)} ${c.seg("BL")}`,
            `L 0 ${formatNum(c.p)} ${c.seg("TL")} Z`,
        ].join(" ");
    }

    function supportsClipPath() {
        return (
            typeof CSS !== "undefined" &&
            typeof CSS.supports === "function" &&
            CSS.supports("clip-path", 'path("M0 0H1V1H0Z")')
        );
    }

    function computeRadius(el, opts) {
        const w = el.offsetWidth;
        const h = el.offsetHeight;
        const halfMin = Math.min(w, h) / 2;

        if (el.getAttribute("data-inner") === "true") {
            const parent = el.parentElement;
            if (parent) {
                const pw = parent.offsetWidth;
                const ph = parent.offsetHeight;
                const pHalf = Math.min(pw, ph) / 2;
                const pR = opts.pill ? pHalf : Math.min(opts.radius ?? 12, pHalf);
                const pad = parseFloat(getComputedStyle(parent).paddingTop) || 3;
                return Math.min(halfMin, Math.max(0, pR - pad));
            }
        }

        if (el.getAttribute("data-role") === "card") {
            return Math.min(halfMin, opts.pill ? 22 : Math.max(0, opts.radius ?? 12));
        }

        return opts.pill ? halfMin : Math.min(halfMin, Math.max(0, opts.radius ?? 12));
    }

    function applySquircle(el, opts = {}) {
        const w = el.offsetWidth;
        const h = el.offsetHeight;
        if (!w || !h) return "";

        const smoothing = opts.smoothing ?? 0.85;
        const preserveSmoothing = opts.preserveSmoothing ?? true;
        const borderWidth = opts.borderWidth ?? 0;
        const r = computeRadius(el, opts);

        const d = squirclePath({
            width: w,
            height: h,
            radius: r,
            smoothing,
            preserveSmoothing,
        });

        if (supportsClipPath()) {
            el.style.clipPath = `path("${d}")`;
            el.style.webkitClipPath = `path("${d}")`;
            el.style.borderRadius = "0px";
        } else {
            el.style.borderRadius = `${r}px`;
        }

        const strokeColor = opts.borderColor ?? el.getAttribute("data-border");
        if (strokeColor) {
            let svg = el.querySelector(":scope > svg.sq-stroke");
            if (!svg) {
                svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
                svg.classList.add("sq-stroke");
                svg.setAttribute("aria-hidden", "true");
                svg.setAttribute("shape-rendering", "geometricPrecision");
                const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
                path.setAttribute("fill", "none");
                svg.appendChild(path);
                el.appendChild(svg);
            }
            if (borderWidth <= 0) {
                svg.style.display = "none";
            } else {
                svg.style.display = "";
                const path = svg.firstElementChild;
                svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
                path.setAttribute("d", d);
                path.setAttribute("stroke", strokeColor);
                path.setAttribute("stroke-width", String(borderWidth * 2));
            }
        }

        return d;
    }

    const api = {
        getCornerParams,
        path: squirclePath,
        apply: applySquircle,
        supportsClipPath,
    };

    if (typeof module !== "undefined" && module.exports) {
        module.exports = api;
    }
    if (global) {
        global.Squircle = api;
    }
})(typeof window !== "undefined" ? window : globalThis);
