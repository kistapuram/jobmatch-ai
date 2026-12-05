/**
 * Landing page behaviour: product tour tabs, plus optional scroll polish.
 * Lenis and GSAP are loaded by the page; everything works without them.
 */
export function initLandingExperience() {
  initTabs();

  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  const { gsap, ScrollTrigger, Lenis } = window;
  const lenis = Lenis ? new Lenis({ duration: 1.05 }) : null;

  if (lenis) {
    document.querySelectorAll('a[href^="#"]:not(.skip-link)').forEach((anchor) => {
      anchor.addEventListener('click', (e) => {
        const target = document.querySelector(anchor.getAttribute('href'));
        if (!target) return;
        e.preventDefault();
        lenis.scrollTo(target, { offset: -80 });
      });
    });
    const raf = (time) => {
      lenis.raf(time);
      requestAnimationFrame(raf);
    };
    requestAnimationFrame(raf);
  }

  if (!gsap || !ScrollTrigger) return;
  gsap.registerPlugin(ScrollTrigger);
  if (lenis) lenis.on('scroll', ScrollTrigger.update);

  gsap.utils.toArray('.lp-reveal').forEach((el) => {
    gsap.from(el, {
      y: 20,
      opacity: 0,
      duration: 0.6,
      ease: 'power2.out',
      clearProps: 'all',
      scrollTrigger: { trigger: el, start: 'top 90%', once: true },
    });
  });

  // Count up the live job total once
  document.querySelectorAll('[data-count-target]').forEach((el) => {
    const target = parseInt(el.dataset.countTarget, 10);
    if (!target) return;
    const state = { value: 0 };
    gsap.to(state, {
      value: target,
      duration: 1,
      ease: 'power2.out',
      onUpdate: () => { el.textContent = Math.round(state.value); },
      scrollTrigger: { trigger: el, start: 'top 95%', once: true },
    });
  });
}

function initTabs() {
  const tabs = Array.from(document.querySelectorAll('.lp-tabs [role="tab"]'));

  function activate(tab) {
    tabs.forEach((other) => {
      const active = other === tab;
      other.classList.toggle('is-active', active);
      other.setAttribute('aria-selected', String(active));
      other.tabIndex = active ? 0 : -1;
      document.getElementById(other.getAttribute('aria-controls')).hidden = !active;
    });
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => activate(tab));
    tab.addEventListener('keydown', (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!step) return;
      e.preventDefault();
      const next = tabs[(i + step + tabs.length) % tabs.length];
      activate(next);
      next.focus();
    });
  });
}
