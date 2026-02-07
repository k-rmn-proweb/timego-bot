import {
  Calendar,
  CreditCard,
  Crown,
  Grid3x3,
  LayoutDashboard,
  LogOut,
  Scissors,
  Users,
} from "lucide-react";
import { Layout as AntLayout, Menu, Button, theme } from "antd";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuthStore } from "@/features/auth";
import logo from './assets/timego-logo.svg'
import s from "./MainLayout.module.scss";

const { Header, Sider, Content } = AntLayout;

const menuItems = [
  { key: "/", icon: <LayoutDashboard size={16} />, label: "Дашборд" },
  { key: "/users", icon: <Users size={16} />, label: "Пользователи" },
  { key: "/masters", icon: <Scissors size={16} />, label: "Мастера" },
  { key: "/bookings", icon: <Calendar size={16} />, label: "Бронирования" },
  { key: "/payments", icon: <CreditCard size={16} />, label: "Платежи" },
  { key: "/services", icon: <Grid3x3 size={16} />, label: "Услуги" },
  { key: "/subscriptions", icon: <Crown size={16} />, label: "Подписки" },
  { key: "/plans", icon: <Crown size={16} />, label: "Планы" },
];

export default function MainLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const logout = useAuthStore((s) => s.logout);
  const admin = useAuthStore((s) => s.admin);
  const {
    token: { colorBgContainer, borderRadiusLG },
  } = theme.useToken();

  return (
    <AntLayout className={s.root}>
      <Sider breakpoint="lg" collapsedWidth="0">
        <div className={s.logo}>
          <img src={logo} alt="logo" height={40} />
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <AntLayout>
        <Header
          className={s.header}
          style={{ background: colorBgContainer }}
        >
          <span>{admin?.first_name ?? admin?.username ?? "Admin"}</span>
          <Button
            icon={<LogOut size={16} />}
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            Выйти
          </Button>
        </Header>
        <Content
          className={s.content}
          style={{
            background: colorBgContainer,
            borderRadius: borderRadiusLG,
          }}
        >
          <Outlet />
        </Content>
      </AntLayout>
    </AntLayout>
  );
}
