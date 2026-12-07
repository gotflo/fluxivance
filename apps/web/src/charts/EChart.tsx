import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { CustomChart, LineChart, ScatterChart } from "echarts/charts";
import {
  AriaComponent,
  GraphicComponent,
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
  GraphicComponent,
  CanvasRenderer,
]);

export interface ChartClick {
  seriesId?: string;
  data?: unknown;
}

/**
 * Une instance ECharts par graphique, créée une fois et mise à jour par setOption.
 * Le canevas est masqué aux lecteurs d'écran : le <figcaption> et le tableau équivalent portent le sens.
 */
export function EChart({
  option,
  height,
  group,
  onClick,
  className,
}: {
  option: EChartsOption;
  height: number;
  group?: string;
  onClick?: (event: ChartClick) => void;
  className?: string;
}) {
  const node = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const click = useRef(onClick);
  click.current = onClick;

  useEffect(() => {
    const element = node.current;
    if (!element) return;
    const instance = echarts.init(element, null, { renderer: "canvas" });
    chart.current = instance;
    instance.on("click", (params) => click.current?.({ seriesId: params.seriesId ?? undefined, data: params.data }));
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
    instance.setOption(option, { replaceMerge: ["series", "graphic"] });
  }, [option]);

  useEffect(() => {
    const instance = chart.current;
    if (!instance || !group) return;
    instance.group = group;
    echarts.connect(group);
  }, [group]);

  return <div ref={node} className={"echart " + (className ?? "")} style={{ height }} aria-hidden="true" />;
}
