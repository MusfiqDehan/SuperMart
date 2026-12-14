"use client";

import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { Skeleton } from "@/components/ui/skeleton";

export default function StorefrontCmsPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const { data, isLoading, isError } = useQuery({
    queryKey: ["storefront", "cms-page", slug],
    queryFn: () => storefrontApi.getPage(slug),
    retry: false,
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12">
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-20 text-center">
        <h1 className="font-heading text-2xl font-bold">Page not found</h1>
      </div>
    );
  }

  return (
    <article className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="font-heading text-3xl font-bold text-foreground sm:text-4xl">
        {String(data.title ?? slug)}
      </h1>
      <div className="mt-6 whitespace-pre-wrap text-base leading-relaxed text-foreground">
        {String(data.content ?? data.body ?? "")}
      </div>
    </article>
  );
}
