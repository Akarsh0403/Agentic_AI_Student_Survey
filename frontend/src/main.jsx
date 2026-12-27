// SWE 645 HW3 - Student Survey | Author: Akarsh Reddy Sattu
// React entry point: renders the App component into #root.
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import "./styles.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
