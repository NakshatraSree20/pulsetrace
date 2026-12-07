import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './style.css';

class SafeRoot extends React.Component<React.PropsWithChildren, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (this.state.failed) return <main className="fatal-state"><div className="brand-mark">!</div><h1>PulseTrace hit an unexpected error</h1><p>Your monitoring data remains stored. Reload the console to continue.</p><button className="primary" onClick={() => window.location.reload()}>Reload console</button></main>;
    return this.props.children;
  }
}

const root=document.getElementById('root');
if(root) createRoot(root).render(<React.StrictMode><SafeRoot><App /></SafeRoot></React.StrictMode>);
