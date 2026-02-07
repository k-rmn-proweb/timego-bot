import { Card, Col, Row, Spin, Statistic, Typography } from "antd";
import { useDashboardStats } from "@/entities/dashboard";
import s from "./DashboardPage.module.scss";

const { Title } = Typography;

export function DashboardPage() {
  const { data, isLoading } = useDashboardStats();

  if (isLoading) {
    return <Spin size="large" className={s.spinner} />;
  }

  if (!data) return null;

  const { stats, bookings_trend } = data;

  return (
    <div>
      <Title level={4}>Дашборд</Title>
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Пользователи" value={stats.total_users} />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="Мастера"
              value={stats.total_masters}
              suffix={`/ ${stats.active_masters} акт.`}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Бронирования" value={stats.total_bookings} />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic title="Выручка" value={stats.total_revenue_formatted} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} className={s.secondRow}>
        <Col xs={24} sm={12}>
          <Card>
            <Statistic title="Бронирования сегодня" value={stats.bookings_today} />
          </Card>
        </Col>
        <Col xs={24} sm={12}>
          <Card>
            <Statistic title="Бронирования за месяц" value={stats.bookings_this_month} />
          </Card>
        </Col>
      </Row>

      {bookings_trend.length > 0 && (
        <Card className={s.trendCard}>
          <Title level={5}>Бронирования за 30 дней</Title>
          <div className={s.tableWrap}>
            <table className={s.trendTable}>
              <thead>
                <tr>
                  {bookings_trend.map((p) => (
                    <th key={p.date} className={s.trendTh}>
                      {p.date.slice(5)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  {bookings_trend.map((p) => (
                    <td key={p.date} className={s.trendTd}>
                      {p.count}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
