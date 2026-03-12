"use client";

import { useEffect } from "react";

interface KeyboardShortcutOptions {
  onSearchFocus?: () => void;
  onNextItem?: () => void;
  onPrevItem?: () => void;
  onAction?: () => void;
}

export function useKeyboardShortcuts({
  onSearchFocus,
  onNextItem,
  onPrevItem,
  onAction,
}: KeyboardShortcutOptions) {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Command/Control + K to focus search
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        onSearchFocus?.();
      }

      // Don't trigger other shortcuts if an input is focused
      if (
        document.activeElement?.tagName === "INPUT" ||
        document.activeElement?.tagName === "TEXTAREA"
      ) {
        return;
      }

      // 'j' for next item
      if (e.key === "j") {
        e.preventDefault();
        onNextItem?.();
      }

      // 'k' for previous item
      if (e.key === "k" && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        onPrevItem?.();
      }

      // 'Enter' for action
      if (e.key === "Enter") {
        onAction?.();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onSearchFocus, onNextItem, onPrevItem, onAction]);
}
