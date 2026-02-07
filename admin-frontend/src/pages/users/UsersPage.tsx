import { Input, Select, Table, Tag, Typography } from "antd";
import type { TablePaginationConfig } from "antd";
import { useMemo, useState } from "react";
import { useUsers } from "@/entities/user";
import type { UserRead } from "@/entities/user";
import s from "./UsersPage.module.scss";

const { Title } = Typography;

const PAGE_SIZE = 20;

export function UsersPage() {
  const [page, setPage] = useState(1);
  const [role, setRole] = useState<string | undefined>();
  const [search, setSearch] = useState("");

  const params = useMemo(() => {
    const p: Record<string, unknown> = {
      offset: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    };
    if (role) p.role = role;
    if (search) p.search = search;
    return p;
  }, [page, role, search]);

  const { data, isLoading } = useUsers(params);

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current ?? 1);
  };

  const roleColors: Record<string, string> = {
    admin: "red",
    master: "blue",
    client: "green",
  };

  return (
    <div>
      <Title level={4}>Пользователи</Title>
      <div className={s.filters}>
        <Input.Search
          placeholder="Поиск по имени / username"
          allowClear
          onSearch={(v) => {
            setSearch(v);
            setPage(1);
          }}
          className={s.searchInput}
        />
        <Select
          placeholder="Роль"
          allowClear
          onChange={(v) => {
            setRole(v);
            setPage(1);
          }}
          className={s.roleSelect}
          options={[
            { label: "Клиент", value: "client" },
            { label: "Мастер", value: "master" },
            { label: "Админ", value: "admin" },
          ]}
        />
      </div>
      <Table<UserRead>
        dataSource={data?.items}
        rowKey="id"
        loading={isLoading}
        pagination={{
          current: page,
          pageSize: PAGE_SIZE,
          total: data?.total,
          showSizeChanger: false,
        }}
        onChange={handleTableChange}
        columns={[
          { title: "ID", dataIndex: "id", width: 70 },
          { title: "Telegram ID", dataIndex: "telegram_id" },
          { title: "Имя", dataIndex: "first_name" },
          { title: "Фамилия", dataIndex: "last_name" },
          { title: "Username", dataIndex: "username" },
          {
            title: "Роль",
            dataIndex: "role",
            render: (r: string) => <Tag color={roleColors[r] ?? "default"}>{r}</Tag>,
          },
          {
            title: "Заблокирован",
            dataIndex: "is_blocked",
            render: (v: boolean) => (v ? <Tag color="red">Да</Tag> : "Нет"),
          },
          { title: "Создан", dataIndex: "created_at", render: (v: string) => v?.slice(0, 10) },
        ]}
      />
    </div>
  );
}
