import { DatePicker, Select, Table, Tag, Typography } from "antd";
import type { TablePaginationConfig } from "antd";
import type { Dayjs } from "dayjs";
import { useMemo, useState } from "react";
import { useBookings } from "@/entities/booking";
import type { BookingRead } from "@/entities/booking";
import s from "./BookingsPage.module.scss";

const { Title } = Typography;
const { RangePicker } = DatePicker;

const statusColors: Record<string, string> = {
  pending_payment: "orange",
  confirmed: "green",
  in_progress: "blue",
  completed: "cyan",
  cancelled_by_client: "red",
  cancelled_by_master: "red",
  no_show: "volcano",
  expired: "default",
};

const PAGE_SIZE = 20;

export function BookingsPage() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<string | undefined>();
  const [dateRange, setDateRange] = useState<[Dayjs | null, Dayjs | null] | null>(null);

  const params = useMemo(() => {
    const p: Record<string, unknown> = {
      offset: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    };
    if (status) p.status = status;
    if (dateRange?.[0]) p.date_from = dateRange[0].format("YYYY-MM-DD");
    if (dateRange?.[1]) p.date_to = dateRange[1].format("YYYY-MM-DD");
    return p;
  }, [page, status, dateRange]);

  const { data, isLoading } = useBookings(params);

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current ?? 1);
  };

  return (
    <div>
      <Title level={4}>Бронирования</Title>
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
            { label: "Ожидает оплаты", value: "pending_payment" },
            { label: "Подтверждено", value: "confirmed" },
            { label: "В процессе", value: "in_progress" },
            { label: "Завершено", value: "completed" },
            { label: "Отменено клиентом", value: "cancelled_by_client" },
            { label: "Отменено мастером", value: "cancelled_by_master" },
            { label: "Не пришёл", value: "no_show" },
            { label: "Истекло", value: "expired" },
          ]}
        />
        <RangePicker
          onChange={(dates) => {
            setDateRange(dates);
            setPage(1);
          }}
        />
      </div>
      <Table<BookingRead>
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
        scroll={{ x: 1000 }}
        columns={[
          { title: "ID", dataIndex: "id", width: 70 },
          { title: "Мастер", dataIndex: "master_name" },
          { title: "Клиент", dataIndex: "client_name" },
          { title: "Услуга", dataIndex: "service_name" },
          { title: "Дата", dataIndex: "booking_date" },
          {
            title: "Время",
            render: (_: unknown, r: BookingRead) =>
              `${r.start_time.slice(0, 5)} - ${r.end_time.slice(0, 5)}`,
          },
          {
            title: "Статус",
            dataIndex: "status",
            render: (s: string) => (
              <Tag color={statusColors[s] ?? "default"}>{s.replace(/_/g, " ")}</Tag>
            ),
          },
          { title: "Цена", dataIndex: "price_formatted" },
          { title: "Создано", dataIndex: "created_at", render: (v: string) => v?.slice(0, 10) },
        ]}
      />
    </div>
  );
}
