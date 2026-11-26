import { constructivePath } from "./paths";

const localPhotosByObjectName: Record<string, string[]> = {
  "Академ М/К": [constructivePath("/constructive/objects/akadem-mk.webp")],
  "Академ МК": [constructivePath("/constructive/objects/akadem-mk.webp")],
  "ЖК Перемены": [constructivePath("/constructive/objects/zhk-peremeny.webp")],
  "Метро": [constructivePath("/constructive/objects/metro.webp")],
  "Предмостная": [constructivePath("/constructive/objects/predmostnaya.webp")],
  "КРП": [constructivePath("/constructive/objects/krp.webp")],
  "Рынок": [constructivePath("/constructive/objects/rynok.webp")],
  "Судостроительная 109": [constructivePath("/constructive/objects/sudostroitelnaya-109.webp")],
  "Три клёна": [constructivePath("/constructive/objects/tri-klena.webp")],
  "7 дом": [constructivePath("/constructive/objects/7-dom.png")],
  "Взлётная 46": [constructivePath("/constructive/objects/city-quarter-vzletnaya.png")],
  "Гладкова 18": [constructivePath("/constructive/objects/gladkova-18.png")],
  "Гладкова 18 ИТП": [constructivePath("/constructive/objects/gladkova-18.png")],
  "Империя": [constructivePath("/constructive/objects/empire.png")],
  "КрасРаб 179А": [constructivePath("/constructive/objects/krasrab-179a.png")],
  "Красноярская": [constructivePath("/constructive/objects/krasnoyarskaya-substation.png")],
  "Ленина 18 DDX": [constructivePath("/constructive/objects/ddx-lenina-18.png")],
  "Премьер Парк": [constructivePath("/constructive/objects/premier-park.png")],
  "Суриков-Центр": [constructivePath("/constructive/objects/surikov-center.png")],
  "Щорса 69": [constructivePath("/constructive/objects/shchorsa-69.png")],
};
const normalizedLocalPhotosByObjectName = Object.fromEntries(
  Object.entries(localPhotosByObjectName).map(([name, urls]) => [name.toLocaleLowerCase("ru-RU"), urls]),
);

export function constructiveObjectImages(name: string, imageUrls?: string[] | null): string[] {
  const localImages = normalizedLocalPhotosByObjectName[name.trim().toLocaleLowerCase("ru-RU")];
  if (localImages) return localImages;
  return imageUrls ?? [];
}
