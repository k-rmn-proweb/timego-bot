import { Button, Card, Divider, Input, message, Typography } from "antd";
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuthStore, loginTelegram, devLogin, getMe } from "@/features/auth";
import s from "./LoginPage.module.scss";

declare global {
  interface Window {
    onTelegramAuth: (user: Record<string, unknown>) => void;
  }
}

const { Title, Text } = Typography;

export function LoginPage() {
  const navigate = useNavigate();
  const setAuth = useAuthStore((s) => s.setAuth);
  const token = useAuthStore((s) => s.token);
  const [telegramId, setTelegramId] = useState("");
  const [devLoading, setDevLoading] = useState(false);

  useEffect(() => {
    if (token) {
      navigate("/", { replace: true });
    }
  }, [token, navigate]);

  const completeLogin = useCallback(
    async (accessToken: string) => {
      useAuthStore.setState({ token: accessToken });
      const admin = await getMe();
      setAuth(accessToken, admin);
      navigate("/", { replace: true });
    },
    [setAuth, navigate],
  );

  const handleTelegramAuth = useCallback(
    async (user: Record<string, unknown>) => {
      try {
        const { access_token } = await loginTelegram(user);
        await completeLogin(access_token);
      } catch {
        message.error("Ошибка авторизации. Вы не админ или данные устарели.");
        useAuthStore.getState().logout();
      }
    },
    [completeLogin],
  );

  const handleDevLogin = async () => {
    const id = Number(telegramId);
    if (!id) {
      message.error("Введите корректный Telegram ID");
      return;
    }
    setDevLoading(true);
    try {
      const { access_token } = await devLogin(id);
      await completeLogin(access_token);
    } catch {
      message.error("Ошибка: неверный Telegram ID или не админ.");
      useAuthStore.getState().logout();
    } finally {
      setDevLoading(false);
    }
  };

  useEffect(() => {
    window.onTelegramAuth = handleTelegramAuth;

    const script = document.createElement("script");
    script.src = "https://telegram.org/js/telegram-widget.js?22";
    script.async = true;
    script.setAttribute(
      "data-telegram-login",
      import.meta.env.VITE_BOT_USERNAME ?? "gotimego_bot",
    );
    script.setAttribute("data-size", "large");
    script.setAttribute("data-onauth", "onTelegramAuth(user)");
    script.setAttribute("data-request-access", "write");

    const container = document.getElementById("telegram-login-container");
    container?.appendChild(script);

    return () => {
      container?.removeChild(script);
    };
  }, [handleTelegramAuth]);

  return (
    <div className={s.container}>
      <Card className={s.card}>
        <Title level={3}>Navbat Admin</Title>
        <Text type="secondary" className={s.subtitle}>
          Войдите через Telegram для доступа к админ-панели
        </Text>
        <div id="telegram-login-container" />

        <Divider>или</Divider>

        <Text type="secondary" className={s.devLabel}>
          Dev-вход по Telegram ID
        </Text>
        <Input
          placeholder="Telegram ID"
          value={telegramId}
          onChange={(e) => setTelegramId(e.target.value)}
          onPressEnter={handleDevLogin}
          className={s.input}
        />
        <Button type="primary" block loading={devLoading} onClick={handleDevLogin}>
          Войти
        </Button>
      </Card>
    </div>
  );
}
