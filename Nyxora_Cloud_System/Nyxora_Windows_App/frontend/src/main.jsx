import React from 'react';
import { createRoot } from 'react-dom/client';
// This controller is an exact copy of the working uploaded app.js.
// The presentation layer does not change its requests, state, or monitoring behavior.
import './legacy-dashboard.js';
import { VisualLayer } from './visual-layer.jsx';

class VisualBoundary extends React.Component {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch() {
    document.body.classList.remove('intro-open', 'nyxora-cursor-on', 'motion-ready');
    const shell = document.getElementById('workspace-interface');
    if (shell) shell.inert = false;
  }
  render() { return this.state.failed ? null : this.props.children; }
}

createRoot(document.getElementById('nyxora-visual-root')).render(<VisualBoundary><VisualLayer /></VisualBoundary>);
