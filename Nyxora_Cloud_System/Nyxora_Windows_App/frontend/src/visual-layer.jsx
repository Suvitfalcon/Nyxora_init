import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CoreScene, FallbackCore, supportsWebGL } from './scene.jsx';
import { Intro } from './intro.jsx';
import { INTRO_SESSION_KEY, QUALITY_STORAGE_KEY } from './cinematics.js';
import { installEnhancements } from './enhancements.js';

const getStored = (key, fallback) => { try { return localStorage.getItem(key) || fallback; } catch { return fallback; } };
const setStored = (key, value) => { try { localStorage.setItem(key, value); } catch {} };
const session = { get: key => { try { return sessionStorage.getItem(key); } catch { return null; } }, set: (key, value) => { try { sessionStorage.setItem(key, value); } catch {} } };
const MODES = ['cinematic', 'balanced', 'still'];

export function Cursor({ enabled }) {
  const ring = useRef();
  const dot = useRef();
  useEffect(() => {
    if (!enabled || !matchMedia('(pointer: fine) and (hover: hover)').matches) return;
    let frame = 0, x = -100, y = -100, rx = -100, ry = -100, initialized = false;
    const controller = new AbortController();
    const { signal } = controller;
    const draw = () => {
      frame = 0;
      rx += (x - rx) * 0.22; ry += (y - ry) * 0.22;
      if (ring.current) ring.current.style.transform = `translate3d(${rx}px,${ry}px,0)`;
      if (dot.current) dot.current.style.transform = `translate3d(${x}px,${y}px,0)`;
      if (Math.abs(x - rx) + Math.abs(y - ry) > 0.15) frame = requestAnimationFrame(draw);
    };
    const move = event => {
      x = event.clientX; y = event.clientY;
      if (!initialized) { rx = x; ry = y; initialized = true; }
      document.body.classList.add('nyxora-cursor-on');
      const element = event.target instanceof Element ? event.target : null;
      document.body.classList.toggle('cursor-interactive', !!element?.closest('button,a,select,[data-finding],input[type="checkbox"]'));
      document.body.classList.toggle('cursor-text', !!element?.closest('input:not([type="checkbox"]),textarea,[contenteditable="true"]'));
      if (!frame) frame = requestAnimationFrame(draw);
    };
    document.addEventListener('pointermove', move, { passive: true, signal });
    document.documentElement.addEventListener('pointerleave', () => document.body.classList.remove('nyxora-cursor-on'), { signal });
    document.addEventListener('pointerdown', () => document.body.classList.add('cursor-down'), { signal });
    document.addEventListener('pointerup', () => document.body.classList.remove('cursor-down'), { signal });
    document.addEventListener('visibilitychange', () => { if (document.hidden) { document.body.classList.remove('nyxora-cursor-on'); cancelAnimationFrame(frame); frame = 0; } }, { signal });
    return () => {
      controller.abort(); cancelAnimationFrame(frame);
      document.body.classList.remove('nyxora-cursor-on', 'cursor-interactive', 'cursor-text', 'cursor-down');
    };
  }, [enabled]);
  if (!enabled) return null;
  return createPortal(<div className="cursor-layer" aria-hidden="true"><div ref={ring} className="cursor-follow"><span /></div><div ref={dot} className="cursor-point"><span /></div></div>, document.body);
}

export function VisualLayer() {
  const prefersReduced = useRef(matchMedia('(prefers-reduced-motion: reduce)'));
  const [quality, setQuality] = useState(() => {
    if (prefersReduced.current.matches) return 'still';
    const saved = getStored(QUALITY_STORAGE_KEY, 'cinematic');
    return MODES.includes(saved) ? saved : 'cinematic';
  });
  const [intro, setIntro] = useState(() => !session.get(INTRO_SESSION_KEY));
  const [webgl, setWebgl] = useState(supportsWebGL);
  const [connection, setConnection] = useState('Connecting to local agent');
  const motion = useRef({ pointer: { x: 0, y: 0 }, scroll: 0, heroProgress: 0, introProgress: 0, spread: 0, exit: 0, quality });
  motion.current.quality = quality;
  const onFallback = useCallback(() => setWebgl(false), []);
  const arrivalTimer = useRef(0);
  const closeIntro = useCallback(() => {
    setIntro(false);
    document.body.classList.add('workspace-arriving');
    clearTimeout(arrivalTimer.current);
    arrivalTimer.current = setTimeout(() => document.body.classList.remove('workspace-arriving'), 1500);
  }, []);
  useEffect(() => () => clearTimeout(arrivalTimer.current), []);
  const replay = useCallback(() => { motion.current.exit = 0; motion.current.introProgress = 0; document.body.classList.remove('workspace-arriving'); setIntro(true); }, []);
  const cycleQuality = useCallback(() => setQuality(previous => MODES[(MODES.indexOf(previous) + 1) % MODES.length]), []);
  useEffect(() => installEnhancements(motion, replay, cycleQuality), [replay, cycleQuality]);
  useEffect(() => {
    document.body.dataset.visualQuality = quality;
    document.body.dataset.webgl = webgl ? 'available' : 'fallback';
    setStored(QUALITY_STORAGE_KEY, quality);
    const label = document.getElementById('visual-quality-label');
    if (label) label.textContent = { cinematic: 'Cinematic', balanced: 'Balanced', still: 'Low motion' }[quality];
    const button = document.getElementById('visual-quality');
    if (button) button.setAttribute('aria-label', `Visual effects: ${quality}. Click to change quality.`);
  }, [quality, webgl]);
  useEffect(() => {
    const query = prefersReduced.current;
    const listener = event => { if (event.matches) setQuality('still'); };
    query.addEventListener('change', listener);
    return () => query.removeEventListener('change', listener);
  }, []);
  useEffect(() => {
    const target = document.getElementById('connection');
    const update = () => setConnection(target?.textContent?.trim() || 'Connecting to local agent');
    const observer = new MutationObserver(update);
    if (target) observer.observe(target, { subtree: true, childList: true, characterData: true });
    update();
    return () => observer.disconnect();
  }, []);
  return <>
    {intro && <Intro quality={quality} motion={motion} webgl={webgl} onFallback={onFallback} onClose={closeIntro} connection={connection} />}
    {createPortal(intro ? <FallbackCore /> : <CoreScene quality={quality} motion={motion} active webgl={webgl} onFallback={onFallback} />, document.getElementById('dashboard-core'))}
    <Cursor enabled={quality !== 'still' && !prefersReduced.current.matches} />
  </>;
}
