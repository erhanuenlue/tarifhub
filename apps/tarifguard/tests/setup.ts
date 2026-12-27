import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => cleanup());

// jsdom draws no page and has no scrollIntoView; tests of the node environment have no Element
if (typeof Element !== "undefined") Element.prototype.scrollIntoView ??= () => {};
