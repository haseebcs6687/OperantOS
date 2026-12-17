"use client";

import React, { createContext, useContext, useState } from "react";

export type OperatingMode = "human" | "agent";

interface OperatingModeContextValue {
  mode: OperatingMode;
  setMode: (mode: OperatingMode) => void;
}

const OperatingModeContext = createContext<OperatingModeContextValue>({
  mode: "human",
  setMode: () => {},
});

export function OperatingModeProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [mode, setMode] = useState<OperatingMode>("human");

  return (
    <OperatingModeContext.Provider value={{ mode, setMode }}>
      {children}
    </OperatingModeContext.Provider>
  );
}

export function useOperatingMode() {
  return useContext(OperatingModeContext);
}
