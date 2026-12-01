import type { ComponentType } from "react";
import { unwrapPageProps, type PageProps } from "./page-props";

export function serverPage(Client: ComponentType) {
  return async function Page(props: PageProps) {
    await unwrapPageProps(props);
    return <Client />;
  };
}
