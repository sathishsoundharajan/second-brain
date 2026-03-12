
import React, { useEffect, useState } from "react";
import { Monitor, Moon, Sun, Shield, Bell, Database, Cloud, Palette } from "lucide-react";

export function SettingsView() {
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const currentTheme = document.documentElement.getAttribute("data-theme") as "light" | "dark";
    if (currentTheme) setTheme(currentTheme);
  }, []);

  const handleThemeChange = (newTheme: "light" | "dark") => {
    setTheme(newTheme);
    localStorage.setItem("theme", newTheme);
    document.documentElement.setAttribute("data-theme", newTheme);
    // Explicitly update layout state using a click on the hidden trigger if available
    // or rely on the document attribute which handled most components
    const trigger = document.getElementById("theme-toggle-trigger");
    if (trigger) trigger.click();
  };

  return (
    <div className="max-w-4xl mx-auto py-12 px-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <header className="mb-12">
        <h1 className="text-4xl font-black tracking-tighter text-foreground mb-4">System Settings</h1>
        <p className="text-muted-foreground text-sm font-medium">Configure your Second Brain node for optimal cognition.</p>
      </header>

      <div className="space-y-12">
        {/* Appearance Section */}
        <section>
          <div className="flex items-center gap-3 mb-6 border-b border-border pb-2">
            <Palette size={18} className="text-accent" />
            <h2 className="text-sm font-black uppercase tracking-widest text-foreground">Visual Interface</h2>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <button 
              onClick={() => handleThemeChange("light")}
              className={`p-6 border-2 rounded-3xl transition-all flex flex-col items-start gap-4 text-left group ${
                theme === "light" ? "border-accent bg-accent/5" : "border-border bg-card hover:border-accent/40"
              }`}
            >
              <div className={`w-12 h-12 rounded-2xl flex items-center justify-center transition-colors ${
                theme === "light" ? "bg-accent text-white" : "bg-muted text-muted-foreground group-hover:text-accent"
              }`}>
                <Sun size={24} />
              </div>
              <div>
                <h3 className="font-bold text-foreground">Light (Oyster)</h3>
                <p className="text-xs text-muted-foreground mt-1">High contrast, warm neutral palette for clarity.</p>
              </div>
              {theme === "light" && <div className="mt-auto text-[10px] font-black uppercase text-accent">Active Protocol</div>}
            </button>

            <button 
              onClick={() => handleThemeChange("dark")}
              className={`p-6 border-2 rounded-3xl transition-all flex flex-col items-start gap-4 text-left group ${
                theme === "dark" ? "border-accent bg-accent/5" : "border-border bg-card hover:border-accent/40"
              }`}
            >
              <div className={`w-12 h-12 rounded-2xl flex items-center justify-center transition-colors ${
                theme === "dark" ? "bg-accent text-white" : "bg-muted text-muted-foreground group-hover:text-accent"
              }`}>
                <Moon size={24} />
              </div>
              <div>
                <h3 className="font-bold text-foreground">Dark (Obsidian)</h3>
                <p className="text-xs text-muted-foreground mt-1">Immersive, low-glare mode for deep work.</p>
              </div>
              {theme === "dark" && <div className="mt-auto text-[10px] font-black uppercase text-accent">Active Protocol</div>}
            </button>
          </div>
        </section>

        {/* Data Persistence */}
        <section>
          <div className="flex items-center gap-3 mb-6 border-b border-border pb-2">
            <Database size={18} className="text-accent" />
            <h2 className="text-sm font-black uppercase tracking-widest text-foreground">Data Connectivity</h2>
          </div>
          
          <div className="bg-card border border-border rounded-[2rem] p-8">
            <div className="flex items-center justify-between mb-8">
              <div className="flex items-center gap-4">
                <div className="w-10 h-10 bg-muted rounded-xl flex items-center justify-center text-muted-foreground">
                  <Monitor size={20} />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-foreground">Local Node Status</h3>
                  <p className="text-[10px] text-muted-foreground">SQLite Engine / Primary Storage active.</p>
                </div>
              </div>
              <span className="px-3 py-1 bg-green-500/10 text-green-500 text-[10px] font-black uppercase rounded-full tracking-widest">Latent</span>
            </div>

            <div className="space-y-4">
              <div className="flex items-center justify-between p-4 bg-muted/40 rounded-2xl border border-border/50">
                <div className="flex items-center gap-3">
                  <Shield size={16} className="text-muted-foreground" />
                  <span className="text-xs font-medium text-foreground">Privacy Shield: Strict</span>
                </div>
                <div className="w-10 h-5 bg-accent rounded-full relative">
                  <div className="absolute right-1 top-1 w-3 h-3 bg-white rounded-full" />
                </div>
              </div>

              <div className="flex items-center justify-between p-4 bg-muted/20 rounded-2xl border border-border/50 opacity-40">
                <div className="flex items-center gap-3">
                  <Cloud size={16} className="text-muted-foreground" />
                  <span className="text-xs font-medium text-foreground">Cloud Sync (Beta)</span>
                </div>
                <button className="text-[9px] font-black uppercase tracking-widest text-accent">Authorize</button>
              </div>
            </div>
          </div>
        </section>

        {/* Notifications */}
        <section>
          <div className="flex items-center gap-3 mb-6 border-b border-border pb-2">
            <Bell size={18} className="text-accent" />
            <h2 className="text-sm font-black uppercase tracking-widest text-foreground">Cognitive Alerts</h2>
          </div>
          
          <div className="bg-card border border-border rounded-[2rem] p-8 flex flex-col gap-6">
             <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-xs font-black uppercase tracking-widest text-foreground">Intelligent Digests</h3>
                  <p className="text-[10px] text-muted-foreground mt-1">Receive AI-curated morning briefings on Telegram.</p>
                </div>
                <div className="w-10 h-5 bg-muted rounded-full relative">
                  <div className="absolute left-1 top-1 w-3 h-3 bg-muted-foreground/30 rounded-full" />
                </div>
             </div>
          </div>
        </section>
      </div>
      
      <footer className="mt-20 pt-10 border-t border-border flex justify-between items-center text-[10px] font-bold text-muted-foreground uppercase tracking-[0.3em]">
        <span>Build v1.1.0-Release</span>
        <span className="text-accent/50">Onyx Horizon Protocol Active</span>
      </footer>
    </div>
  );
}
