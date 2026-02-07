import { Trash2 } from "lucide-react";
import { Button, Modal, Select, Table, Tag, Typography, message } from "antd";
import type { TablePaginationConfig } from "antd";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMasters, useDeleteMaster } from "@/entities/master";
import type { MasterRead } from "@/entities/master";
import s from "./MastersPage.module.scss";

const { Title } = Typography;

const PAGE_SIZE = 20;

export function MastersPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const [isActive, setIsActive] = useState<boolean | undefined>();

  const params = useMemo(() => {
    const p: Record<string, unknown> = {
      offset: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    };
    if (isActive !== undefined) p.is_active = isActive;
    return p;
  }, [page, isActive]);

  const { data, isLoading } = useMasters(params);
  const deleteMutation = useDeleteMaster();

  const handleTableChange = (pagination: TablePaginationConfig) => {
    setPage(pagination.current ?? 1);
  };

  return (
    <div>
      <Title level={4}>Мастера</Title>
      <div className={s.filters}>
        <Select
          placeholder="Статус"
          allowClear
          onChange={(v) => {
            setIsActive(v);
            setPage(1);
          }}
          className={s.statusSelect}
          options={[
            { label: "Активные", value: true },
            { label: "Неактивные", value: false },
          ]}
        />
      </div>
      <Table<MasterRead>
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
        onRow={(record) => ({
          onClick: () => navigate(`/masters/${record.id}`),
          style: { cursor: "pointer" },
        })}
        columns={[
          { title: "ID", dataIndex: "id", width: 70 },
          { title: "Имя", dataIndex: "display_name" },
          { title: "Slug", dataIndex: "slug" },
          { title: "Username", dataIndex: "username" },
          { title: "Локация", dataIndex: "location" },
          {
            title: "Статус",
            dataIndex: "is_active",
            render: (v: boolean) =>
              v ? <Tag color="green">Активен</Tag> : <Tag color="default">Неактивен</Tag>,
          },
          {
            title: "Модерация",
            dataIndex: "is_approved",
            render: (v: boolean, record: MasterRead) =>
              !record.is_onboarded ? (
                <Tag>Не пройден</Tag>
              ) : v ? (
                <Tag color="green">Одобрен</Tag>
              ) : record.is_active ? (
                <Tag color="orange">На модерации</Tag>
              ) : (
                <Tag color="red">Отклонён</Tag>
              ),
          },
          { title: "Создан", dataIndex: "created_at", render: (v: string) => v?.slice(0, 10) },
          {
            title: "",
            key: "actions",
            width: 50,
            render: (_: unknown, record: MasterRead) => (
              <Button
                danger
                type="text"
                icon={<Trash2 size={16} />}
                onClick={(e) => {
                  e.stopPropagation();
                  Modal.confirm({
                    title: "Удалить мастера?",
                    content: `«${record.display_name}» будет удалён. Это действие необратимо.`,
                    okText: "Удалить",
                    okType: "danger",
                    cancelText: "Отмена",
                    onOk: async () => {
                      try {
                        await deleteMutation.mutateAsync(record.id);
                        message.success("Мастер удалён");
                      } catch (err: unknown) {
                        const status = (err as { response?: { status?: number } })?.response
                          ?.status;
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
                }}
              />
            ),
          },
        ]}
      />
    </div>
  );
}
