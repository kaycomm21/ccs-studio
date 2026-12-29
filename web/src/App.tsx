import { lazy, Suspense, useEffect, useState } from "react";
import { CartProvider } from "./hooks/useCart";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Loading } from "./components/EmptyState";
import { NavShell } from "./components/NavShell";
import { safeDecode, splitHash } from "./lib/url";

// 17개 페이지 React.lazy 코드 스플리팅
const CockpitPage = lazy(() => import("./pages/CockpitPage"));
const QueuePage = lazy(() => import("./pages/QueuePage"));
const PackagesPage = lazy(() => import("./pages/PackagesPage"));
const BlogStudioPage = lazy(() => import("./pages/BlogStudioPage"));
const BidsPage = lazy(() => import("./pages/BidsPage"));
const HomeBoardPage = lazy(() => import("./pages/HomeBoardPage"));
const ChartPage = lazy(() => import("./pages/ChartPage"));
const SurgePage = lazy(() => import("./pages/SurgePage"));
const RankPage = lazy(() => import("./pages/RankPage"));
const ChannelPage = lazy(() => import("./pages/ChannelPage"));
const ComparePage = lazy(() => import("./pages/ComparePage"));
const AboutPage = lazy(() => import("./pages/AboutPage"));
const TrendPage = lazy(() => import("./pages/TrendPage"));
const SearchPage = lazy(() => import("./pages/SearchPage"));
const CalcPage = lazy(() => import("./pages/CalcPage"));
const OverseasPage = lazy(() => import("./pages/OverseasPage"));
const KidsPage = lazy(() => import("./pages/KidsPage"));

function useHash() {
  const [h, setH] = useState(location.hash || "#/");
  useEffect(() => {
    const f = () => {
      setH(location.hash || "#/");
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", f);
    return () => removeEventListener("hashchange", f);
  }, []);
  return h;
}

export default function App() {
  const h = useHash();
  const [path, qs] = splitHash(h);
  const params = new URLSearchParams(qs);

  let page;
  if (path.startsWith("/ch/")) page = <ChannelPage key={path} id={safeDecode(path.slice(4))} />;
  else if (path === "/queue") page = <QueuePage />;
  else if (path === "/packages") page = <PackagesPage />;
  else if (path === "/blog") page = <BlogStudioPage key={qs} pkg={params.get("pkg") ?? undefined} />;
  else if (path === "/bids") page = <BidsPage />;
  else if (path === "/yt") page = <HomeBoardPage />;
  else if (path === "/chart") page = <ChartPage />;
  else if (path === "/surge") page = <SurgePage />;
  else if (path === "/rank") page = <RankPage />;
  else if (path === "/overseas") page = <OverseasPage />;
  else if (path === "/trend") page = <TrendPage />;
  else if (path === "/search") page = <SearchPage q={params.get("q") ?? ""} />;
  else if (path === "/compare") page = <ComparePage ids={(params.get("ids") || "").split(",").filter(Boolean)} add={params.get("add") ?? undefined} />;
  else if (path === "/calc") page = <CalcPage id={params.get("id") ?? ""} />;
  else if (path === "/kids") page = <KidsPage />;
  else if (path === "/about") page = <AboutPage />;
  else if (path === "/cockpit" || path === "/" || path === "") page = <CockpitPage />;
  else page = <CockpitPage />;

  return (
    <CartProvider>
      <NavShell activeHash={`#${path || "/"}`}>
        <ErrorBoundary key={path}>
          <Suspense fallback={<Loading />}>
            {page}
          </Suspense>
        </ErrorBoundary>
      </NavShell>
    </CartProvider>
  );
}
