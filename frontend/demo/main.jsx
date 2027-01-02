import { simulateJoin, simulateRaid } from './fakeBackend.js' // must load first
import { createRoot } from 'react-dom/client'
import App from '../src/App.jsx'
import '../src/styles.css'
import './demo.css'

createRoot(document.getElementById('demo-bar')).render(
  <div className="demo-bar">
    <span>
      <strong>Simulation.</strong> All names and data are invented. Nothing connects to Discord or
      AWS, and nothing you type leaves your browser.{' '}
      <a href="https://louisl.dev/privacy">Privacy</a> · <a href="https://louisl.dev/terms">Terms</a>
    </span>
    <button className="primary" onClick={simulateJoin}>
      Simulate a join
    </button>
    <button className="danger" onClick={simulateRaid}>
      Simulate a raid
    </button>
  </div>,
)

createRoot(document.getElementById('root')).render(<App />)

// Screenshot helper: index.html#raid starts with a raid already in the list
if (window.location.hash === '#raid') setTimeout(simulateRaid, 600)
