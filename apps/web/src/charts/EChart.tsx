import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { CustomChart, LineChart, ScatterChart } from "echarts/charts";
import {
  AriaComponent,
  GridComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";

echarts.use([
  LineChart,
  ScatterChart,
  CustomChart,
  GridComponent,
  TooltipComponent,
  AriaComponent,
  MarkAreaComponent,
  MarkLineComponent,
  CanvasRenderer,
]);

/**
 * Une instance ECharts par graphique, créée une fois et mise à jour par setOption.
 * Le canevas est masqué aux lecteurs d'écran : le <figcaption> et le tableau équivalent portent le sens.
 */
export function EChart({
  option,
  height,
}: {
  option: EChartsOption;
  height: number;
}) {
  const node = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const element = node.current;
    if (!element) return;
    const instance = echarts.init(element, null, { renderer: "canvas" });
    chart.current = instance;
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(element);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    const instance = chart.current;
    if (!instance) return;
    instance.setOption(option, { replaceMerge: ["series"] });
  }, [option]);

  return <div ref={node} className="echart" style={{ height }} aria-hidden="true" />;
}
