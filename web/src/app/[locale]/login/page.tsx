import { LoginForm } from "./login-form";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ manual?: string | string[] }>;
}) {
  const { manual } = await searchParams;
  return <LoginForm autoLogin={manual !== "1"} />;
}
