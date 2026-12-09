import React, { useCallback, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CoreScene } from './scene.jsx';
import { chapterAt, clamp, introPose, smooth, INTRO_SESSION_KEY } from './cinematics.js';

const CHAPTERS = [
  { name: 'The reveal', number: '01', top: 'See the', bottom: 'unseen.', caption: 'A new perspective on your digital world.', text: 'Follow the color. Explore the space.\nBring your secret exposures into view.', position: 0 },
  { name: 'The orbit', number: '02', top: 'Zoom out.', bottom: 'Think bigger.', caption: 'One workspace. A wider field of vision.', text: 'Pull back to see the whole picture.\nYour sources, connected by your choices.', position: 0.48 },
  { name: 'The arrival', number: '03', top: 'Zoom in.', bottom: 'Take control.', caption: 'Your command center is on the other side.', text: 'Move closer to what matters.\nYour local dashboard is ready when you are.', position: 0.83 },
];

const Arrow = () => <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>;
const Mark = () => <svg viewBox="0 0 48 48" fill="none" aria-hidden="true"><path d="M9 11h7l16 22V11h7v27h-7L16 16v22H9V11Z" fill="currentColor" /><circle cx="39" cy="7" r="2" fill="#ff8b93" /></svg>;

export function Intro({ quality, motion, webgl, onFallback, onClose, connection }) {
  const ref = useRef();
  const closeRef = useRef(false);
  const exitFrame = useRef(0);
  const tourFrame = useRef(0);
  const progressRef = useRef(0);
  const qualityRef = useRef(quality);
  qualityRef.current = quality;
  const [closing, setClosing] = useState(false);
  const [fast, setFast] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const chapter = chapterAt(progress);
  const copy = CHAPTERS[chapter];

  const stopTour = useCallback(() => {
    cancelAnimationFrame(tourFrame.current);
    tourFrame.current = 0;
    setPlaying(false);
  }, []);

  const exit = useCallback((skip = false) => {
    if (closeRef.current) return;
    closeRef.current = true;
    stopTour();
    setClosing(true);
    const instant = skip || qualityRef.current === 'still';
    setFast(instant);
    const start = performance.now();
    const duration = instant ? 70 : 1850;
    const tick = now => {
      const p = clamp((now - start) / duration);
      motion.current.exit = instant ? 0 : p;
      const pose = introPose({ progress: progressRef.current, exit: p });
      if (ref.current) {
        ref.current.style.setProperty('--flight', instant ? '0' : String(p));
        ref.current.style.setProperty('--portal-flash', instant ? '0' : String(pose.flash));
        ref.current.style.setProperty('--exit-opacity', String(instant ? p : smooth((p - 0.77) / 0.23)));
        ref.current.style.setProperty('--fallback-zoom', String(clamp(10.6 / Math.max(pose.distance, 1), 0.65, 5)));
      }
      if (p < 1) exitFrame.current = requestAnimationFrame(tick);
      else {
        motion.current.exit = 0;
        motion.current.introProgress = 0;
        try { sessionStorage.setItem(INTRO_SESSION_KEY, 'yes'); } catch {}
        onClose();
      }
    };
    exitFrame.current = requestAnimationFrame(tick);
  }, [motion, onClose, stopTour]);

  const setScene = useCallback(value => {
    if (closeRef.current) return;
    const p = clamp(value);
    progressRef.current = p;
    motion.current.introProgress = p;
    setProgress(p);
    const pose = introPose({ progress: p, reduced: qualityRef.current === 'still' });
    if (ref.current) {
      ref.current.style.setProperty('--journey', String(p));
      ref.current.style.setProperty('--fallback-zoom', String(10.6 / pose.distance));
      ref.current.style.setProperty('--fallback-turn', `${pose.rotationY * 25}deg`);
    }
    if (p >= 1) exit();
  }, [exit, motion]);

  const playTour = useCallback(() => {
    if (closeRef.current) return;
    stopTour();
    setPlaying(true);
    const from = progressRef.current;
    const start = performance.now();
    const duration = qualityRef.current === 'still' ? 120 : Math.max(1600, (1 - from) * 7200);
    const tick = now => {
      const p = clamp((now - start) / duration);
      setScene(from + (1 - from) * p);
      if (p < 1 && !closeRef.current) tourFrame.current = requestAnimationFrame(tick);
    };
    tourFrame.current = requestAnimationFrame(tick);
  }, [setScene, stopTour]);

  const jump = value => { stopTour(); setScene(value); };

  useLayoutEffect(() => {
    const workspace = document.getElementById('workspace-interface');
    const previous = document.activeElement;
    workspace.inert = true;
    motion.current.introProgress = 0;
    motion.current.exit = 0;
    document.body.classList.add('intro-open');
    const focus = setTimeout(() => ref.current?.querySelector('.intro-enter')?.focus({ preventScroll: true }), 100);
    const wheel = event => {
      if (event.ctrlKey) return; // Keep the browser's accessibility zoom available.
      event.preventDefault();
      if (closeRef.current) return;
      stopTour();
      const pixels = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? innerHeight : 1);
      setScene(progressRef.current + clamp(pixels, -180, 180) / 1440);
    };
    const key = event => {
      if (event.key === 'Escape') { event.preventDefault(); exit(true); return; }
      const steps = { ArrowDown: 0.12, ArrowRight: 0.12, ArrowUp: -0.12, ArrowLeft: -0.12, PageDown: 0.32, PageUp: -0.32 };
      if (Object.hasOwn(steps, event.key)) {
        event.preventDefault(); stopTour(); setScene(progressRef.current + steps[event.key]);
      }
      if (event.key === 'Tab') {
        const buttons = [...ref.current.querySelectorAll('button:not(:disabled)')];
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (event.shiftKey && (document.activeElement === first || !ref.current.contains(document.activeElement))) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    let touchY = null;
    const touchStart = event => { touchY = event.touches.length === 1 ? event.touches[0].clientY : null; };
    const touchMove = event => {
      if (touchY === null || event.touches.length !== 1 || closeRef.current) return;
      if (event.cancelable) event.preventDefault();
      const next = event.touches[0].clientY;
      stopTour(); setScene(progressRef.current + (touchY - next) / 720); touchY = next;
    };
    const touchEnd = () => { touchY = null; };
    const hide = () => { if (document.hidden) stopTour(); };
    const el = ref.current;
    window.addEventListener('wheel', wheel, { passive: false });
    window.addEventListener('keydown', key);
    el.addEventListener('touchstart', touchStart, { passive: true });
    el.addEventListener('touchmove', touchMove, { passive: false });
    el.addEventListener('touchend', touchEnd, { passive: true });
    document.addEventListener('visibilitychange', hide);
    return () => {
      workspace.inert = false;
      clearTimeout(focus); cancelAnimationFrame(exitFrame.current); cancelAnimationFrame(tourFrame.current);
      window.removeEventListener('wheel', wheel); window.removeEventListener('keydown', key);
      el.removeEventListener('touchstart', touchStart); el.removeEventListener('touchmove', touchMove); el.removeEventListener('touchend', touchEnd);
      document.removeEventListener('visibilitychange', hide);
      document.body.classList.remove('intro-open');
      if (previous instanceof HTMLElement && previous !== document.body) previous.focus({ preventScroll: true });
    };
  }, [exit, motion, setScene, stopTour]);

  return createPortal(<section ref={ref} className={'intro-screen chromatic-intro' + (closing ? ' intro-exiting' : '') + (fast ? ' intro-skipping' : '')} data-chapter={chapter} role="dialog" aria-modal="true" aria-labelledby="intro-title">
    <div className="intro-aurora" aria-hidden="true"><i /><i /><i /></div>
    <div className="intro-grain" aria-hidden="true" />
    <div className="intro-grid" aria-hidden="true" />
    <div className="intro-wordmark" aria-hidden="true">NYXORA</div>
    <header className="intro-nav">
      <div className="intro-logo"><Mark /><span>NYXORA<span className="logo-period">.</span></span><span className="intro-edition">CHROMATIC EXPERIENCE / 02</span></div>
      <div className="intro-nav-right"><span className="intro-edition-pill"><i />A NEW DIMENSION</span><button className="intro-skip" onClick={() => exit(true)}>Skip intro <span>↗</span></button></div>
    </header>
    <div className="intro-main">
      <div className="intro-copy">
        <div className="intro-eyebrow"><span className="chapter-number">{copy.number}</span><span>{copy.caption}</span></div>
        <div key={chapter} className="chapter-copy"><h1 id="intro-title"><span className="intro-title-line">{copy.top}</span><span className="intro-title-line intro-title-gradient">{copy.bottom}</span></h1><p>{copy.text}</p></div>
        <div className="intro-actions"><button className="intro-enter" onClick={() => exit()}><span>Enter Nyxora</span><span className="intro-enter-icon"><Arrow /></span></button><button className="intro-tour" aria-pressed={playing} onClick={playing ? stopTour : playTour}><span>{playing ? 'Ⅱ' : '▷'}</span>{playing ? 'Pause sequence' : 'Play full sequence'}</button></div>
        <div className="intro-connection"><i className={connection === 'Local agent connected' ? 'is-connected' : ''} />{connection}</div>
      </div>
      <div className="intro-visual" aria-hidden="true"><div className="portal-aura" /><CoreScene variant="intro" quality={quality} motion={motion} active webgl={webgl} onFallback={onFallback} /><span className="intro-annotation annotation-top"><i />CHROMATIC CORE</span><span className="intro-annotation annotation-bottom"><i />YOUR WORLD. IN FOCUS.</span><div className="intro-coordinate"><span>NYX / 02</span><span>SHIFT YOUR PERSPECTIVE</span></div><div className="portal-orbit-tag tag-cyan"><b>↗</b>LOCAL</div><div className="portal-orbit-tag tag-pink"><b>✧</b>IN YOUR CONTROL</div></div>
      <div className="intro-scene-index" aria-hidden="true"><span>THE EXPERIENCE</span><strong>{copy.number}<i>/ 03</i></strong></div>
    </div>
    <footer className="intro-footer">
      <div className="intro-scroll"><span className="scroll-mouse"><i /></span><span>Scroll or swipe<small>Up to rewind · down to explore</small></span></div>
      <nav className="intro-chapters" aria-label="3D scene chapters">{CHAPTERS.map((item, index) => <button key={item.number} className={chapter === index ? 'active' : ''} aria-pressed={chapter === index} onClick={() => jump(item.position)}><span>{item.number}</span>{item.name}<i /></button>)}</nav>
      <div className="intro-sequence-meter"><span>SCENE POSITION</span><div><strong>{String(Math.round(progress * 100)).padStart(2, '0')}</strong><span> / 100</span></div></div>
    </footer>
    <div className="journey-line" role="progressbar" aria-label="3D experience position" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress * 100)}><span /></div>
    <div className="portal-flash" aria-hidden="true" />
  </section>, document.body);
}
