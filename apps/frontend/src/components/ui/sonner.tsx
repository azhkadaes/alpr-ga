import { Toaster as Sonner } from "sonner";

import { useTheme } from "@/lib/theme";

type ToasterProps = React.ComponentProps<typeof Sonner>;

const Toaster = ({ ...props }: ToasterProps) => {
  const { theme } = useTheme();

  return (
    <Sonner
      theme={theme}
      className="toaster group"
      toastOptions={{
        classNames: {
          toast:
            "group toast relative overflow-hidden border border-border/80 bg-background/95 text-foreground shadow-[0_18px_50px_-24px_rgb(15_23_42_/_0.45)] backdrop-blur-xl supports-[backdrop-filter]:bg-background/78",
          description: "group-[.toast]:text-muted-foreground",
          success: "border-l-2 border-l-success",
          error: "border-l-2 border-l-danger",
          warning: "border-l-2 border-l-warning",
          info: "border-l-2 border-l-primary",
          actionButton: "group-[.toast]:bg-primary group-[.toast]:text-primary-foreground",
          cancelButton: "group-[.toast]:bg-muted group-[.toast]:text-muted-foreground",
          closeButton:
            "border-border/70 bg-background/80 text-muted-foreground hover:text-foreground",
        },
      }}
      {...props}
    />
  );
};

export { Toaster };
