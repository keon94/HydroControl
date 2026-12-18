// SPDX-License-Identifier: MIT
/** The page's entry point: mounts the app into index.html's #app. */
import { mount } from "svelte";

import "./app.css";
import App from "./App.svelte";

const target = document.getElementById("app");
if (!target) {
  throw new Error("index.html has no #app to mount into");
}
mount(App, { target });
