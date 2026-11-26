import { ServiceCommandMap, type ServiceMapObject } from "./service-command-map";

const constructiveObjects: ServiceMapObject[] = [
  { id: "objects", name: "ОБЪЕКТЫ", mark: "▦", description: "Ведите строительные объекты и этапы работ в одном рабочем контуре.", href: "/cabinet/objects" },
  { id: "tasks", name: "ЗАДАЧИ", mark: "☑", description: "Назначайте и контролируйте задачи по строительным проектам.", href: "/cabinet/overview" },
  { id: "work-hours", name: "РАБОТЫ И ЧАСЫ", mark: "◷", description: "Фиксируйте часы и выполненные работы с привязкой к объектам.", href: "/cabinet/timesheet" },
  { id: "materials", name: "МАТЕРИАЛЫ", mark: "⬡", description: "Учитывайте объёмы и остатки материалов на строительных объектах.", href: "/cabinet/objects" },
  { id: "warehouses", name: "СКЛАДЫ", mark: "▤", description: "Управляйте перемещением материалов между складами и объектами.", href: "/cabinet/warehouses" },
  { id: "asmet", name: "ProMan · БОТ", mark: "✣", description: "Интеллектуальный бот внутри Constructive для работы с данными контура.", href: "/cabinet/asmet" },
];

export function ConstructiveLanding() {
  return (
    <ServiceCommandMap
      product="CONSTRUCTIVE"
      logo="/command-center/constructive.webp"
      tagline="УПРАВЛЕНИЕ СТРОИТЕЛЬНЫМИ ПРОЕКТАМИ"
      description="Ведите строительные объекты и задачи, фиксируйте выполненные работы и часы, контролируйте материалы и их перемещение между складами."
      objects={constructiveObjects}
      loginHref="/login"
      registerHref="/register"
      centralHref="/login"
      showNodeDescriptions
    />
  );
}
