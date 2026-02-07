import { Table, Tag, Typography } from "antd";
import { usePlans } from "@/entities/plan";

const { Title } = Typography;

export function PlansPage() {
  const { data: plans, isLoading } = usePlans();

  return (
    <div>
      <Title level={4}>Планы подписок</Title>
      <Table
        dataSource={plans}
        rowKey="id"
        loading={isLoading}
        pagination={false}
        columns={[
          { title: "ID", dataIndex: "id", width: 70 },
          { title: "Название", dataIndex: "display_name" },
          { title: "Код", dataIndex: "name" },
          { title: "Цена/мес", dataIndex: "price_monthly_formatted" },
          {
            title: "Цена/год",
            dataIndex: "price_yearly",
            render: (v: number | null) => (v != null ? v.toLocaleString() : "—"),
          },
          { title: "Макс. услуг", dataIndex: "max_services", width: 120 },
          { title: "Макс. броней/мес", dataIndex: "max_bookings_per_month", width: 160 },
          {
            title: "Активен",
            dataIndex: "is_active",
            render: (v: boolean) => (
              <Tag color={v ? "green" : "default"}>{v ? "Да" : "Нет"}</Tag>
            ),
          },
        ]}
      />
    </div>
  );
}
