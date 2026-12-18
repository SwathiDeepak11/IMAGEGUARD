import { Component } from 'react';
import { ThemeProvider } from './components/Theme';
import { ToastProvider } from './components/Toast';
import { AppShell } from './components/Layout';
import { EmptyState } from './components/ui';
import { Compass } from './components/icons';
import { Link, useRoute } from './services/router';
import Landing from './pages/Landing';
import Dashboard from './pages/Dashboard';
import Analyze from './pages/Analyze';
import Analyzing from './pages/Analyzing';
import Results from './pages/Results';
import History from './pages/History';
import Demo from './pages/Demo';
import Settings from './pages/Settings';
import About from './pages/About';

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  componentDidUpdate(prev) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }
  render() {
    if (this.state.error) {
      return (
        <div className="mx-auto max-w-xl p-10">
          <EmptyState
            title="This page hit an unexpected error"
            message={String(this.state.error.message || this.state.error)}
            action={<button className="btn-primary" onClick={() => window.location.reload()}>Reload</button>}
          />
        </div>
      );
    }
    return this.props.children;
  }
}

function NotFound() {
  return (
    <EmptyState icon={Compass} title="Page not found" message="That address does not exist in IMAGEGUARD AI." action={<Link to="/dashboard" className="btn-primary">Go to the dashboard</Link>} />
  );
}

export default function App() {
  const route = useRoute();
  let page;
  switch (route.name) {
    case 'landing':
      page = <Landing />;
      break;
    case 'dashboard':
      page = <Dashboard />;
      break;
    case 'analyze':
      page = <Analyze />;
      break;
    case 'analyzing':
      page = <Analyzing id={route.params.id} />;
      break;
    case 'results':
      page = <Results id={route.params.id} />;
      break;
    case 'history':
      page = <History />;
      break;
    case 'demo':
      page = <Demo />;
      break;
    case 'settings':
      page = <Settings />;
      break;
    case 'about':
      page = <About />;
      break;
    default:
      page = <NotFound />;
  }

  return (
    <ThemeProvider>
      <ToastProvider>
        <ErrorBoundary resetKey={route.path}>
          {route.name === 'landing' ? page : <AppShell route={route}>{page}</AppShell>}
        </ErrorBoundary>
      </ToastProvider>
    </ThemeProvider>
  );
}
