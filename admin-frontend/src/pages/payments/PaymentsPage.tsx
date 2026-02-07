import { Select, Table, Tag, Typography } from "antd";
import type { TablePaginationConfig } from "antd";
import { useMemo, useState } from "react";
import { usePayments } from "@/entities/payment";
import s from "./PaymentsPage.module.scss";

const { Title } = Typography;

const statusColors: Record<string, string> = {
  pending: "orange",
  completed: "green",
  refunded: "red",
  partially_refunded: "volcano",
  failed: "default",
};

const PAGE_SIZE = 20;

export function PaymentsPage() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<string | undefined>();
  const [provider, setProvider] = useState<string | undefined>();

  const params = useMemo(() => {
    const p: Record<string, unknown> = {
      offset: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    };
    if (status) p.status = status;
    if (provider) p.provider = provider;
    return p;
  }, [page, status, provider]);

  const { data, isLoading } = usePayments(params);

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current ?? 1);
  };

  return (
    <div>
      <Title level={4}>Платежи</Title>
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
            { label: "В ожидании", value: "pending" },
            { label: "Завершён", value: "completed" },
            { label: "Возвращён", value: "refunded" },
            { label: "Частичный возврат", value: "partially_refunded" },
            { label: "Ошибка", value: "failed" },
          ]}
        />
        <Select
          placeholder="Провайдер"
          allowClear
          onChange={(v) => {
            setProvider(v);
            setPage(1);
          }}
          className={s.providerSelect}
          options={[
            { label: "Click", value: "click" },
            { label: "Payme", value: "payme" },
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
          { title: "Сумма", dataIndex: "amount_formatted" },
          { title: "Тип", dataIndex: "payment_type" },
          { title: "Провайдер", dataIndex: "provider", render: (v: string) => v?.toUpperCase() },
          {
            title: "Статус",
            dataIndex: "status",
            render: (s: string) => (
              <Tag color={statusColors[s] ?? "default"}>{s.replace(/_/g, " ")}</Tag>
            ),
          },
          { title: "Booking ID", dataIndex: "booking_id" },
          { title: "User ID", dataIndex: "payer_user_id" },
          { title: "Создан", dataIndex: "created_at", render: (v: string) => v?.slice(0, 10) },
        ]}
      />
    </div>
  );
}
