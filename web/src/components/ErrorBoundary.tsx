import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { hasError: boolean; message: string };

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error?.message || "알 수 없는 오류" };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("ErrorBoundary caught:", error, info.componentStack);
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <div className="empty-card" role="alert">
        <div className="empty-ic">⚠️</div>
        <h3>화면을 그리는 중 문제가 발생했어요</h3>
        <p className="small muted">{this.state.message}</p>
        <div className="row-actions" style={{ justifyContent: "center" }}>
          <button type="button" className="btn" onClick={() => { location.hash = "#/"; location.reload(); }}>
            홈으로 이동
          </button>
          <button type="button" className="btn ghost" onClick={() => this.setState({ hasError: false, message: "" })}>
            다시 시도
          </button>
        </div>
      </div>
    );
  }
}
