import { Component, type PropsWithChildren } from 'react';

export class Boundary extends Component<PropsWithChildren> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <main role="alert">
        <h1>Match centre unavailable</h1>
        <a href="/">Reload Krikbuzz Live</a>
      </main>
    ) : (
      this.props.children
    );
  }
}
