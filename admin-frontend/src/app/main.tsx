import {ConfigProvider} from "antd";
import ruRU from "antd/locale/ru_RU";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import QueryProvider from "@/app/providers/QueryProvider";
import App from "@/app/App";
import "./styles/index.scss";



ReactDOM.createRoot(document.getElementById("root")!).render(
  <ConfigProvider locale={ruRU} theme={{
    token: {
      colorPrimary: '#3688BF'
    }
  }}>
    <QueryProvider>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryProvider>
  </ConfigProvider>,
);
