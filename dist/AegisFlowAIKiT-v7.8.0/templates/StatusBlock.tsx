"use client";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

type State = "loading" | "empty" | "error" | "denied" | "offline" | "warning" | "online";
const labels = {
  loading: "正在加载", empty: "暂无记录", error: "读取失败", denied: "无访问权限",
  offline: "离线", warning: "需关注", online: "在线",
};

export function StatusBlock({ state, onRetry, device, reading }: {
  state: State; onRetry: () => void; device: string; reading?: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{device}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4" aria-live="polite">
        <Badge variant={state === "error" ? "destructive" : "secondary"}>{labels[state]}</Badge>
        {state === "online" && <p className="text-foreground">{reading ?? "暂无读数"}</p>}
        {(state === "error" || state === "offline") && <Button onClick={onRetry}>重新连接</Button>}
      </CardContent>
    </Card>
  );
}
