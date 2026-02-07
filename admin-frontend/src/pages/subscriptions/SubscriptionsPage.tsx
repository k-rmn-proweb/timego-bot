import { Select, Table, Tag, Typography } from "antd";
import type { TablePaginationConfig } from "antd";
import { useMemo, useState } from "react";
import { useSubscriptions } from "@/entities/subscription";
import s from "./SubscriptionsPage.module.scss";

const { Title } = Typography;

const statusColors: Record<string, string> = {
  active: "green",
  expired: "default",
  cancelled: "red",
};

const PAGE_SIZE = 20;

export function SubscriptionsPage() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<string | undefined>();

  const params = useMemo(() => {
    const p: Record<string, unknown> = {
      offset: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    };
    if (status) p.status = status;
    return p;
  }, [page, status]);

  const { data, isLoading } = useSubscriptions(params);

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current ?? 1);
  };

  return (
    <div>
      <Title level={4}>Подписки</Title>
      <div className={s.filters}>
        <Select
          placeholder="Статус"
          allowClear
          onChange={(v) => {
            setStatus(v);
            setPage(1);
          }}
          className={s.statusSelect}
          options={[
            { label: "Активна", value: "active" },
            { label: "Истекла", value: "expired" },
            { label: "Отменена", value: "cancelled" },
          ]}
        />
      </div>
      <Table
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
          { title: "Мастер", dataIndex: "master_name" },
          { title: "План", dataIndex: "plan_name" },
          {
            title: "Статус",
            dataIndex: "status",
            render: (s: string) => (
              <Tag color={statusColors[s] ?? "default"}>{s}</Tag>
            ),
          },
          { title: "Период", dataIndex: "billing_period" },
          {
            title: "Начало периода",
            dataIndex: "current_period_start",
            render: (v: string) => v?.slice(0, 10),
          },
          {
            title: "Конец периода",
            dataIndex: "current_period_end",
            render: (v: string) => v?.slice(0, 10),
          },
          {
            title: "Автопродление",
            dataIndex: "auto_renew",
            render: (v: boolean) => (
              <Tag color={v ? "green" : "default"}>{v ? "Да" : "Нет"}</Tag>
            ),
          },
          {
            title: "Создана",
            dataIndex: "created_at",
            render: (v: string) => v?.slice(0, 10),
          },
        ]}
      />
    </div>
  );
}
