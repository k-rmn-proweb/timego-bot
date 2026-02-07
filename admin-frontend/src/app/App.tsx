import { Route, Routes } from "react-router-dom";
import MainLayout from "@/app/layouts/MainLayout";
import ProtectedRoute from "@/app/guards/ProtectedRoute";
import { LoginPage } from "@/pages/login/LoginPage";
import { DashboardPage } from "@/pages/dashboard/DashboardPage";
import { UsersPage } from "@/pages/users/UsersPage";
import { MastersPage } from "@/pages/masters/MastersPage";
import { MasterDetailPage } from "@/pages/masters/MasterDetailPage";
import { BookingsPage } from "@/pages/bookings/BookingsPage";
import { PaymentsPage } from "@/pages/payments/PaymentsPage";
import { ServicesPage } from "@/pages/services/ServicesPage";
import { SubscriptionsPage } from "@/pages/subscriptions/SubscriptionsPage";
import { PlansPage } from "@/pages/plans/PlansPage";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <MainLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="/masters" element={<MastersPage />} />
        <Route path="/masters/:id" element={<MasterDetailPage />} />
        <Route path="/bookings" element={<BookingsPage />} />
        <Route path="/payments" element={<PaymentsPage />} />
        <Route path="/services" element={<ServicesPage />} />
        <Route path="/subscriptions" element={<SubscriptionsPage />} />
        <Route path="/plans" element={<PlansPage />} />
      </Route>
    </Routes>
  );
}
