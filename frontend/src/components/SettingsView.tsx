import React, { useEffect, useState } from "react";
import { Monitor, Moon, Sun, Shield, Bell, Database, Cloud, Palette, Loader2, Smartphone, Globe, Copy, Check } from "lucide-react";
import { useTheme } from "@/context/ThemeProvider";
import { fetchConfig, updateConfig, fetchNetworkInfo } from "@/lib/api";

export function SettingsView() {
  const { theme, setTheme } = useTheme();
  const [config, setConfig] = useState<any>(null);
  const [network, setNetwork] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    Promise.all([fetchConfig(), fetchNetworkInfo()])
      .then(([configData, networkData]) => {
        setConfig(configData);
        setNetwork(networkData);
        setLoading(false);
      })
      .catch(err => {
        console.error("Failed to fetch settings:", err);
        setLoading(false);
      });
  }, []);

  const handleThemeChange = async (newTheme: "light" | "dark") => {
    setTheme(newTheme);
    try {
      await updateConfig({ theme: newTheme });
    } catch (err) {
      console.error("Failed to persist theme:", err);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center p-20">
        <Loader2 className="animate-spin text-accent" size={40} />
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto py-12 px-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <header className="mb-12">
        <h1 className="text-4xl font-black tracking-tighter text-foreground mb-4">System Settings</h1>
        <p className="text-muted-foreground text-sm font-medium">Configure your Second Brain node for optimal cognition.</p>
      </header>

      <div className="grid grid-cols-1 gap-12">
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

        {/* Intelligence Section */}
        <section>
          <div className="flex items-center gap-3 mb-6 border-b border-border pb-2">
            <Database size={18} className="text-accent" />
            <h2 className="text-sm font-black uppercase tracking-widest text-foreground">Pipeline Configuration</h2>
          </div>
          
          <div className="bg-card border border-border rounded-[2rem] p-8 space-y-8">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-foreground">Collection Interval</h3>
                <p className="text-[10px] text-muted-foreground">How often RSS and YouTube feeds are scanned (Hours).</p>
              </div>
              <input 
                type="number"
                defaultValue={config?.collect_interval_hours}
                onChange={(e) => updateConfig({ collect_interval_hours: parseInt(e.target.value) })}
                className="w-20 p-2 bg-muted border border-border rounded-xl text-center text-xs font-bold"
              />
            </div>

            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-foreground">Morning Digest Hour</h3>
                <p className="text-[10px] text-muted-foreground">Standard 24h format for Telegram briefings.</p>
              </div>
              <input 
                type="number"
                defaultValue={config?.morning_digest_hour}
                onChange={(e) => updateConfig({ morning_digest_hour: parseInt(e.target.value) })}
                className="w-20 p-2 bg-muted border border-border rounded-xl text-center text-xs font-bold"
              />
            </div>
          </div>
        </section>
        
        {/* Mobile & Network Section */}
        <section>
          <div className="flex items-center gap-3 mb-6 border-b border-border pb-2">
            <Smartphone size={18} className="text-accent" />
            <h2 className="text-sm font-black uppercase tracking-widest text-foreground">Mobile & Remote Access</h2>
          </div>
          
          <div className="bg-card border border-border rounded-[2rem] p-8">
            <div className="flex flex-col md:flex-row gap-8 items-start">
              <div className="flex-1 space-y-4">
                <div className="space-y-1">
                  <h3 className="text-sm font-bold text-foreground">Local Network Pairing</h3>
                  <p className="text-[10px] text-muted-foreground leading-relaxed">
                    Access your Second Brain from any device on your Wi-Fi. Perfect for iPad reading or mobile capture.
                  </p>
                </div>
                
                <div className="flex items-center gap-2 p-3 bg-muted border border-border rounded-2xl">
                  <Globe size={14} className="text-accent shrink-0" />
                  <code className="text-[11px] font-mono flex-1 truncate">
                    {network ? `http://${network.local_ip}:3000` : "Detecting..."}
                  </code>
                  <button 
                    onClick={() => {
                      const url = `http://${network?.local_ip}:3000`;
                      navigator.clipboard.writeText(url);
                      setCopied(true);
                      setTimeout(() => setCopied(false), 2000);
                    }}
                    className="p-2 hover:bg-accent/10 rounded-lg transition-colors text-accent"
                  >
                    {copied ? <Check size={14} /> : <Copy size={14} />}
                  </button>
                </div>
              </div>
              
              <div className="flex-1 space-y-4">
                <div className="space-y-1">
                  <h3 className="text-sm font-bold text-foreground">Install as App (PWA)</h3>
                  <p className="text-[10px] text-muted-foreground leading-relaxed">
                    Open the link above on your phone and select <b>"Add to Home Screen"</b> for a premium native experience.
                  </p>
                </div>
                
                <div className="flex gap-4">
                  <div className="flex-1 p-4 bg-accent/5 border border-accent/20 rounded-2xl flex flex-col items-center gap-2">
                    <div className="w-8 h-8 rounded-full bg-accent text-white flex items-center justify-center text-[10px] font-black">iOS</div>
                    <span className="text-[9px] font-bold text-muted-foreground text-center line-clamp-2">"Share" → "Add to Home Screen"</span>
                  </div>
                  <div className="flex-1 p-4 bg-accent/5 border border-accent/20 rounded-2xl flex flex-col items-center gap-2">
                    <div className="w-8 h-8 rounded-full bg-accent text-white flex items-center justify-center text-[10px] font-black">DROID</div>
                    <span className="text-[9px] font-bold text-muted-foreground text-center line-clamp-2">"Menu" → "Install App"</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Status Footer */}
        <footer className="mt-8 pt-6 border-t border-border flex justify-between items-center text-[10px] font-bold text-muted-foreground uppercase tracking-[0.2em]">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
            <span>Local Node Sync Active</span>
          </div>
          <span>Build v1.1.0-Release</span>
        </footer>
      </div>
    </div>
  );
}
