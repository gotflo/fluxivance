import { createRoot } from "react-dom/client";
import "@fontsource/poppins/400.css";
import "@fontsource/poppins/500.css";
import "@fontsource/poppins/600.css";
import "@fontsource/poppins/700.css";
import "@fontsource-variable/geist-mono/wght.css";
import "./design/tokens.css";
import "./style.css";
import App from "./App";

createRoot(document.getElementById("root")!).render(<App />);
