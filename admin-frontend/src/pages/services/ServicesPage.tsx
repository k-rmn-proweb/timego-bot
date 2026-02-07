import { InputNumber, Select, Table, Tag, Typography } from "antd";
import type { TablePaginationConfig } from "antd";
import { useMemo, useState } from "react";
import { useServices } from "@/entities/service";
import type { ServiceRead } from "@/entities/service";
import s from "./ServicesPage.module.scss";

const { Title } = Typography;

const PAGE_SIZE = 20;

export function ServicesPage() {
  const [page, setPage] = useState(1);
  const [masterId, setMasterId] = useState<number | undefined>();
  const [isActive, setIsActive] = useState<boolean | undefined>();

  const params = useMemo(() => {
    const p: Record<string, unknown> = {
      offset: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    };
    if (masterId !== undefined) p.master_id = masterId;
    if (isActive !== undefined) p.is_active = isActive;
    return p;
  }, [page, masterId, isActive]);

  const { data, isLoading } = useServices(params);

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current ?? 1);
  };

  return (
    <div>
      <Title level={4}>Услуги</Title>
      <div className={s.filters}>
        <InputNumber
          placeholder="Master ID"
          className={s.masterIdInput}
          min={1}
          value={masterId}
          onChange={(v) => {
            setMasterId(v ?? undefined);
            setPage(1);
          }}
        />
        <Select
          placeholder="Активна"
          allowClear
          onChange={(v) => {
            setIsActive(v);
            setPage(1);
          }}
          className={s.activeSelect}
          options={[
            { label: "Да", value: true },
            { label: "Нет", value: false },
          ]}
        />
      </div>
      <Table<ServiceRead>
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
          { title: "Название", dataIndex: "name" },
          { title: "Master ID", dataIndex: "master_id", width: 100 },
          { title: "Длительность (мин)", dataIndex: "duration_minutes", width: 150 },
          { title: "Цена", dataIndex: "price_formatted" },
          {
            title: "Депозит",
            render: (_: unknown, r: ServiceRead) =>
              r.deposit_percent != null
                ? `${r.deposit_percent}%`
                : r.deposit_amount != null
                  ? r.deposit_amount
                  : "—",
          },
          {
            title: "Активна",
            dataIndex: "is_active",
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
