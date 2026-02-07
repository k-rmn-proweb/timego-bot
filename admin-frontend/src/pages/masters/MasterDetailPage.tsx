import { Trash2 } from "lucide-react";
import {
  Button,
  Card,
  Col,
  Descriptions,
  Modal,
  Row,
  Spin,
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import { useNavigate, useParams } from "react-router-dom";
import { useMaster, useDeleteMaster, useApproveMaster, useRejectMaster } from "@/entities/master";
import s from "./MasterDetailPage.module.scss";

const { Title } = Typography;

const DAY_NAMES = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];

export function MasterDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { data: master, isLoading } = useMaster(id ? Number(id) : undefined);
  const deleteMutation = useDeleteMaster();
  const approveMutation = useApproveMaster();
  const rejectMutation = useRejectMaster();

  const handleApprove = async () => {
    if (!id) return;
    try {
      await approveMutation.mutateAsync(Number(id));
      message.success("Мастер одобрен");
    } catch {
      message.error("Ошибка при одобрении мастера");
    }
  };

  const handleReject = async () => {
    if (!id) return;
    Modal.confirm({
      title: "Отклонить мастера?",
      content: "Мастер будет деактивирован и не сможет принимать записи.",
      okText: "Отклонить",
      okType: "danger",
      cancelText: "Отмена",
      onOk: async () => {
        try {
          await rejectMutation.mutateAsync(Number(id));
          message.success("Мастер отклонён");
        } catch {
          message.error("Ошибка при отклонении мастера");
        }
      },
    });
  };

  const handleDelete = () => {
    if (!id) return;
    Modal.confirm({
      title: "Удалить мастера?",
      content: "Это действие необратимо. Мастер и все связанные данные будут удалены.",
      okText: "Удалить",
      okType: "danger",
      cancelText: "Отмена",
      onOk: async () => {
        try {
          await deleteMutation.mutateAsync(Number(id));
          message.success("Мастер удалён");
          navigate("/masters");
        } catch (err: unknown) {
          const status = (err as { response?: { status?: number } })?.response?.status;
          if (status === 409) {
            message.error(
              "Невозможно удалить мастера с активными бронированиями или подписками",
            );
          } else {
            message.error("Ошибка при удалении мастера");
          }
        }
      },
    });
  };

  if (isLoading) {
    return <Spin size="large" className={s.spinner} />;
  }

  if (!master) return <Title level={4}>Мастер не найден</Title>;

  return (
    <div>
      <div className={s.headerRow}>
        <Title level={4} className={s.headerTitle}>
          {master.display_name}
          {master.is_onboarded && !master.is_approved && (
            <Tag
              color={master.is_active ? "orange" : "red"}
              style={{ marginLeft: 12, verticalAlign: "middle" }}
            >
              {master.is_active ? "На модерации" : "Отклонён"}
            </Tag>
          )}
        </Title>
        <div style={{ display: "flex", gap: 8 }}>
          {master.is_onboarded && !master.is_approved && (
            <Button type="primary" onClick={handleApprove}>
              Одобрить
            </Button>
          )}
          {master.is_onboarded && !master.is_approved && master.is_active && (
            <Button danger onClick={handleReject}>
              Отклонить
            </Button>
          )}
          <Button danger icon={<Trash2 size={16} />} onClick={handleDelete}>
            Удалить
          </Button>
        </div>
      </div>

      <Descriptions bordered column={{ xs: 1, sm: 2 }} className={s.descriptions}>
        <Descriptions.Item label="ID">{master.id}</Descriptions.Item>
        <Descriptions.Item label="Slug">{master.slug}</Descriptions.Item>
        <Descriptions.Item label="Telegram ID">{master.telegram_id}</Descriptions.Item>
        <Descriptions.Item label="Username">{master.username ?? "—"}</Descriptions.Item>
        <Descriptions.Item label="Локация">{master.location ?? "—"}</Descriptions.Item>
        <Descriptions.Item label="Таймзона">{master.timezone}</Descriptions.Item>
        <Descriptions.Item label="Статус">
          {master.is_active ? (
            <Tag color="green">Активен</Tag>
          ) : (
            <Tag color="default">Неактивен</Tag>
          )}
        </Descriptions.Item>
        <Descriptions.Item label="Модерация">
          {!master.is_onboarded ? (
            <Tag>Не пройден</Tag>
          ) : master.is_approved ? (
            <Tag color="green">Одобрен</Tag>
          ) : master.is_active ? (
            <Tag color="orange">На модерации</Tag>
          ) : (
            <Tag color="red">Отклонён</Tag>
          )}
        </Descriptions.Item>
        <Descriptions.Item label="Экстренные отмены">
          {master.emergency_cancel_count}
        </Descriptions.Item>
        <Descriptions.Item label="Описание" span={2}>
          {master.description ?? "—"}
        </Descriptions.Item>
      </Descriptions>

      <Row gutter={[24, 24]}>
        <Col xs={24} lg={12}>
          <Card title="Услуги">
            <Table
              dataSource={master.services}
              rowKey="id"
              pagination={false}
              size="small"
              columns={[
                { title: "Название", dataIndex: "name" },
                {
                  title: "Длительность",
                  dataIndex: "duration_minutes",
                  render: (v: number) => `${v} мин`,
                },
                { title: "Цена", dataIndex: "price_formatted" },
                {
                  title: "Активна",
                  dataIndex: "is_active",
                  render: (v: boolean) => (v ? "Да" : "Нет"),
                },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} lg={12}>
          <Card title="Расписание">
            <Table
              dataSource={master.schedule}
              rowKey="id"
              pagination={false}
              size="small"
              columns={[
                {
                  title: "День",
                  dataIndex: "day_of_week",
                  render: (v: number) => DAY_NAMES[v] ?? v,
                },
                { title: "Начало", dataIndex: "start_time" },
                { title: "Конец", dataIndex: "end_time" },
                {
                  title: "Рабочий",
                  dataIndex: "is_working",
                  render: (v: boolean) =>
                    v ? <Tag color="green">Да</Tag> : <Tag color="default">Нет</Tag>,
                },
              ]}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}
