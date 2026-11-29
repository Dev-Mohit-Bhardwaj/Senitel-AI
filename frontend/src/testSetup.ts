import "@testing-library/jest-dom";

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

if (typeof globalThis.ResizeObserver === "undefined") {
  globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
}

if (typeof HTMLMediaElement !== "undefined") {
  HTMLMediaElement.prototype.play = async () => {};
  HTMLMediaElement.prototype.load = () => {};
}
