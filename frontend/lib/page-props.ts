export type PageProps = {
  params?: Promise<Record<string, string | string[]>>;
  searchParams?: Promise<Record<string, string | string[] | undefined>>;
};

export async function unwrapPageProps(props: PageProps) {
  if (props.params) await props.params;
  if (props.searchParams) await props.searchParams;
}
