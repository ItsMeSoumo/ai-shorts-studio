import { useEffect, useState } from "react";
import { BookOpen, Clapperboard, GraduationCap, Palette, ShieldCheck } from "lucide-react";
import { Workspace, workspaceApi } from "@/api";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { Home } from "@/pages/Home";
import { JobView } from "@/pages/JobView";
import { ReferencesPage } from "@/pages/ReferencesPage";
import { SourceView } from "@/pages/SourceView";
import { StylesPage } from "@/pages/StylesPage";
import { TrainPage } from "@/pages/TrainPage";

// Tiny hash router: a handful of screens, no router dependency needed.
function useRoute(): string {
  const [hash, setHash] = useState(window.location.hash || "#/");
  useEffect(() => {
    const onChange = () => {
      setHash(window.location.hash || "#/");
      window.scrollTo({ top: 0 });
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return hash;
}

export function App() {
  const route = useRoute();
  const job = route.match(/^#\/jobs\/(.+)$/);
  const source = route.match(/^#\/sources\/(.+)$/);
  const styles = route.match(/^#\/styles(?:\/(.+))?$/);
  const refs = route.match(/^#\/references(?:\/(.+))?$/);
  const trainRoute = route.match(/^#\/train(?:\/study\/([^?]+))?(?:\?(.*))?$/);

  return (
    <TooltipProvider>
      <div className="min-h-screen">
        <header className="bg-primary text-primary-foreground sticky top-0 z-20 shadow-sm">
          <div className="mx-auto flex h-14 max-w-7xl items-center gap-6 px-4 sm:px-6">
            <a href="#/" className="flex items-center gap-2 font-semibold tracking-tight">
              <span className="bg-brand-peach text-primary flex size-7 items-center justify-center rounded-md">
                <Clapperboard className="size-4" />
              </span>
              Shorts Studio
            </a>
            <nav className="flex items-center gap-1 text-sm">
              <NavLink href="#/" active={!styles && !refs && !trainRoute}>Make shorts</NavLink>
              <NavLink href="#/references" active={!!refs}><BookOpen className="size-4" /> References</NavLink>
              <NavLink href="#/train" active={!!trainRoute}><GraduationCap className="size-4" /> Train</NavLink>
              <NavLink href="#/styles" active={!!styles}><Palette className="size-4" /> Styles</NavLink>
            </nav>
            <WorkspaceSwitcher />
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
          <ErrorBoundary resetKey={route}>
            {job ? <JobView id={decodeURIComponent(job[1])} />
              : source ? <SourceView id={decodeURIComponent(source[1])} />
              : trainRoute ? <TrainPage studyId={trainRoute[1] ? decodeURIComponent(trainRoute[1]) : undefined}
                query={trainRoute[2]} />
              : refs ? <ReferencesPage id={refs[1] ? decodeURIComponent(refs[1]) : undefined} />
              : styles ? <StylesPage id={styles[1] ? decodeURIComponent(styles[1]) : undefined} />
              : <Home />}
          </ErrorBoundary>
        </main>
      </div>
      <Toaster richColors position="top-right" theme="light" />
    </TooltipProvider>
  );
}

function NavLink({ href, active, children }: { href: string; active: boolean; children: React.ReactNode }) {
  return (
    <a href={href} className={cn("flex items-center gap-1.5 rounded-md px-3 py-1.5 transition",
      active ? "bg-white/15 text-white" : "text-white/75 hover:bg-white/10 hover:text-white")}>{children}</a>
  );
}

/** ADR-0030: the workspace (brand) everything on screen belongs to. Switching reloads the app in that workspace. */
function WorkspaceSwitcher() {
  const [list, setList] = useState<Workspace[]>([]);
  const current = workspaceApi.current();
  useEffect(() => { workspaceApi.list().then(setList).catch(() => setList([])); }, []);
  const name = list.find((w) => w.id === current)?.name ?? "Personal Studio";
  return (
    <span className="ml-auto flex items-center gap-2 text-xs text-white/80">
      <ShieldCheck className="hidden size-3.5 md:block" />
      {list.length > 1 ? (
        <select aria-label="Workspace" value={current} onChange={(e) => workspaceApi.choose(e.target.value)}
          className="rounded-md border border-white/30 bg-transparent px-2 py-1 text-sm font-medium text-white">
          {list.map((w) => <option key={w.id} value={w.id} className="text-black">{w.name}</option>)}
        </select>
      ) : <span className="text-sm font-medium text-white">{name}</span>}
      <span className="hidden md:inline">· nothing is published without your approval</span>
    </span>
  );
}
