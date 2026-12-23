import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { Puzzle, Scissors, MonitorSmartphone } from "lucide-react";
import { Workshop } from "./Workshop";
import { Demo, type Pack } from "./Demo";
import "./style.css";
function App() {
  const [tab, switchTo] = useState(0),
    [pack, load] = useState<Pack>();
  useEffect(() => {
    const base = "/demo-puzzle/";
    fetch(base + "manifest.json")
      .then((r) => r.json())
      .then((manifest) => load({ base, manifest }));
  }, []);
  return (
    <main>
      <header>
        <b>
          <Puzzle />
          拼图工坊
        </b>
        <small>PUZZLE STUDIO</small>
        <span>●　本地运行</span>
      </header>
      <nav>
        {["拼图组件演示 & 五大场景", "原图拆拼图工作台"].map((s, i) => (
          <button key={s} aria-pressed={i === tab} onClick={() => switchTo(i)}>
            {i ? <Scissors /> : <MonitorSmartphone />}
            {s}
          </button>
        ))}
      </nav>
      {pack && (
        <>
          <div hidden={tab !== 0}>
            <Demo pack={pack} />
          </div>
          <div hidden={tab !== 1}>
            <Workshop demo={pack} />
          </div>
        </>
      )}
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
