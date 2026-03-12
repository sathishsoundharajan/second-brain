"use client";

import { JetBrains_Mono, Outfit } from "next/font/google";
import { useEffect, useState } from "react";
import "./globals.css";

const jetbrainsMono = JetBrains_Mono({
  variable: "--font-jetbrains-mono",
  subsets: ["latin"],
});

const outfit = Outfit({
  variable: "--font-outfit",
  subsets: ["latin"],
  weight: ["300", "400", "500", "600", "700", "800", "900"],
});

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const savedTheme = localStorage.getItem("theme") as "light" | "dark" | null;
    const initialTheme = savedTheme || "light";
    setTheme(initialTheme);
    document.documentElement.setAttribute("data-theme", initialTheme);
  }, []);

  const toggleTheme = () => {
    const newTheme = theme === "light" ? "dark" : "light";
    setTheme(newTheme);
    localStorage.setItem("theme", newTheme);
    document.documentElement.setAttribute("data-theme", newTheme);
  };

  return (
    <html lang="en" data-theme={theme}>
      <body className={`${jetbrainsMono.variable} ${outfit.variable} antialiased font-sans bg-background text-foreground transition-colors duration-300`}>
        {/* Pass toggleTheme via a custom event or context if needed, but for now we'll use a window event for simplicity across components */}
        <div onClick={(e) => {
          if ((e.target as HTMLElement).id === "theme-toggle-trigger") toggleTheme();
        }}>
          {children}
        </div>
      </body>
    </html>
  );
}
