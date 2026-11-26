import ScoutCustomerPage from "../customer/page";
import { ConstructiveView } from "../constructive-view";
import { requireConstructiveSession } from "../constructive/cabinet/auth";

export default async function CabinetPage() {
  if (process.env.NEXT_PUBLIC_APP_PRODUCT === "constructive") {
    await requireConstructiveSession("/constructive/cabinet");
    return <ConstructiveView />;
  }
  return <ScoutCustomerPage />;
}
