export function installEnhancements(motion, onReplay, onQuality) {
  const controller = new AbortController();
  const { signal } = controller;
  const canHover = window.matchMedia('(hover: hover) and (pointer: fine)');
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  const enhanced = new WeakSet();
  let currentCard = null;
  let scrollFrame = 0;
  let observerFrame = 0;
  const reveal = new IntersectionObserver(entries => {
    for (const entry of entries) if (entry.isIntersecting) {
      entry.target.classList.add('is-visible');
      reveal.unobserve(entry.target);
    }
  }, { threshold: 0.07, rootMargin: '0px 0px -20px 0px' });
  const enhance = () => {
    document.querySelectorAll('.panel,.stat,.page-header,.quiet-note').forEach(element => {
      if (enhanced.has(element)) return;
      enhanced.add(element);
      element.classList.add('reveal-element');
      reveal.observe(element);
    });
  };
  const onScroll = () => {
    if (scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => {
      scrollFrame = 0;
      const available = document.documentElement.scrollHeight - innerHeight;
      const progress = available > 0 ? Math.min(scrollY / available, 1) : 0;
      motion.current.scroll = Math.min(scrollY / innerHeight, 2);
      const hero = document.querySelector('.pulse-panel');
      if (hero) {
        const box = hero.getBoundingClientRect();
        motion.current.heroProgress = box.height > 0 ? Math.max(0, Math.min(-box.top / box.height, 1)) : 0;
      }
      const line = document.querySelector('.scroll-progress');
      if (line) line.style.transform = `scaleX(${progress})`;
      const ambience = document.querySelector('.ambient-grid');
      const animated = !reduce.matches && motion.current.quality !== 'still';
      if (ambience && animated) ambience.style.transform = `translate3d(0,${Math.max(scrollY * -0.05, -120)}px,0)`;
      // Read all visible card bounds before writing styles to keep scrolling smooth.
      const layers = [...document.querySelectorAll('.page:not(.hidden) .panel')].map(card => ({ card, box: card.getBoundingClientRect() })).filter(({ box }) => box.height > 0 && box.bottom > -50 && box.top < innerHeight + 50);
      for (const { card, box } of layers) {
        const depth = animated ? Math.max(-1, Math.min((box.top + box.height * 0.5 - innerHeight * 0.5) / (innerHeight * 0.8), 1)) : 0;
        card.style.setProperty('--scroll-tilt', `${depth * -6.5}deg`);
        card.style.setProperty('--scroll-scale', String(1 - Math.abs(depth) * 0.04));
        card.style.setProperty('--scroll-lift', `${depth * -14}px`);
      }
      document.body.classList.toggle('has-scrolled', scrollY > 22);
    });
  };
  document.addEventListener('pointermove', event => {
    motion.current.pointer.x = (event.clientX / innerWidth - 0.5) * 2;
    motion.current.pointer.y = (event.clientY / innerHeight - 0.5) * 2;
    if (!canHover.matches || reduce.matches || motion.current.quality === 'still') return;
    const card = event.target instanceof Element ? event.target.closest('.stat,.source-card,.guide-card,.settings-panel') : null;
    if (currentCard && currentCard !== card) {
      currentCard.style.setProperty('--tilt-x', '0deg');
      currentCard.style.setProperty('--tilt-y', '0deg');
    }
    currentCard = card;
    if (!card) return;
    const rect = card.getBoundingClientRect();
    const x = Math.max(0, Math.min((event.clientX - rect.left) / rect.width, 1));
    const y = Math.max(0, Math.min((event.clientY - rect.top) / rect.height, 1));
    card.style.setProperty('--tilt-x', `${(0.5 - y) * 4}deg`);
    card.style.setProperty('--tilt-y', `${(x - 0.5) * 5}deg`);
    card.style.setProperty('--spot-x', `${x * 100}%`);
    card.style.setProperty('--spot-y', `${y * 100}%`);
  }, { passive: true, signal });
  document.documentElement.addEventListener('pointerleave', () => {
    motion.current.pointer = { x: 0, y: 0 };
    if (currentCard) {
      currentCard.style.setProperty('--tilt-x', '0deg');
      currentCard.style.setProperty('--tilt-y', '0deg');
      currentCard = null;
    }
  }, { signal });
  document.addEventListener('click', event => {
    const target = event.target instanceof Element ? event.target.closest('button') : null;
    if (!target) return;
    if (target.id === 'replay-intro' || target.hasAttribute('data-replay-intro')) onReplay();
    if (target.id === 'visual-quality') onQuality();
    if (target.dataset.page || target.dataset.goto || target.id === 'setup-btn' || target.id === 'help-btn') {
      const page = document.querySelector('.page:not(.hidden)');
      if (page) {
        page.classList.remove('page-arrive');
        void page.offsetWidth;
        page.classList.add('page-arrive');
      }
      if (scrollY > 220) window.scrollTo({ top: 0, behavior: reduce.matches || motion.current.quality === 'still' ? 'instant' : 'smooth' });
      onScroll();
    }
  }, { signal });
  const mutation = new MutationObserver(() => {
    if (!observerFrame) observerFrame = requestAnimationFrame(() => { observerFrame = 0; enhance(); onScroll(); });
  });
  mutation.observe(document.querySelector('.shell'), { childList: true, subtree: true });
  addEventListener('scroll', onScroll, { passive: true, signal });
  addEventListener('resize', onScroll, { passive: true, signal });
  document.body.classList.add('motion-ready');
  enhance();
  onScroll();
  return () => {
    controller.abort();
    reveal.disconnect();
    mutation.disconnect();
    cancelAnimationFrame(scrollFrame);
    cancelAnimationFrame(observerFrame);
    document.body.classList.remove('motion-ready');
  };
}
