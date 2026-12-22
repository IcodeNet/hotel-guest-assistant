import "@testing-library/jest-dom/vitest";

// jsdom has no layout engine, so it lacks the browser APIs the thread viewport uses to
// keep the latest message in view. These stand-ins do nothing.
class NoopResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= NoopResizeObserver as unknown as typeof ResizeObserver;
Element.prototype.scrollTo ??= function scrollTo() {};
Element.prototype.scrollIntoView ??= function scrollIntoView() {};

// Unmount each test's screen before the next one starts.
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
afterEach(() => cleanup());
