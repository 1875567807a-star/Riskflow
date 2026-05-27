import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import BigScreenPage from "./BigScreenPage";
import "./index.css";

const pathname = window.location.pathname.replace(/\/+$/, "") || "/";
const RootComponent = pathname === "/bigscreen" ? BigScreenPage : App;

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <RootComponent />
  </React.StrictMode>
);
