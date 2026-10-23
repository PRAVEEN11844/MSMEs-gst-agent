import { motion } from "framer-motion";
import { User, Shield, Bell, Palette, LogOut, Mail, Calendar, Chrome } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";

const SettingsPage = () => {
  const { user, signOut } = useAuth();

  const joinedDate = user?.metadata?.creationTime
    ? new Date(user.metadata.creationTime).toLocaleDateString("en-IN", {
        year: "numeric",
        month: "long",
        day: "numeric",
      })
    : null;

  return (
    <div className="p-4 md:p-6 space-y-6 max-w-2xl mx-auto">
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
        <h1 className="text-xl font-bold text-foreground">Settings</h1>
        <p className="text-sm text-muted-foreground">Manage your preferences</p>
      </motion.div>

      {/* Profile card */}
      {user && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="bg-card rounded-xl shadow-soft border border-border overflow-hidden"
        >
          {/* Cover gradient */}
          <div className="h-20 gradient-primary opacity-80" />

          <div className="px-5 pb-5">
            {/* Avatar */}
            <div className="flex items-end justify-between -mt-8 mb-4">
              {user.photoURL ? (
                <img
                  src={user.photoURL}
                  alt={user.displayName || "User"}
                  className="w-16 h-16 rounded-full border-4 border-card object-cover shadow-elevated"
                />
              ) : (
                <div className="w-16 h-16 rounded-full border-4 border-card gradient-primary flex items-center justify-center shadow-elevated">
                  <User className="w-7 h-7 text-white" />
                </div>
              )}
              <button
                id="profile-signout-btn"
                onClick={signOut}
                className="flex items-center gap-1.5 text-xs text-destructive hover:text-destructive/80 transition-colors px-3 py-1.5 rounded-lg hover:bg-destructive/10"
              >
                <LogOut className="w-3.5 h-3.5" />
                Sign out
              </button>
            </div>

            <h2 className="text-base font-semibold text-foreground">
              {user.displayName || "FinSight User"}
            </h2>

            <div className="mt-3 space-y-2">
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Mail className="w-4 h-4 flex-shrink-0" />
                <span>{user.email || "—"}</span>
              </div>
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                <Chrome className="w-4 h-4 flex-shrink-0" />
                <span>Google Account</span>
              </div>
              {joinedDate && (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Calendar className="w-4 h-4 flex-shrink-0" />
                  <span>Joined {joinedDate}</span>
                </div>
              )}
            </div>

            <div className="mt-3 inline-flex items-center gap-1.5 text-xs text-green-600 bg-green-50 dark:bg-green-900/20 px-2.5 py-1 rounded-full font-medium">
              <div className="w-1.5 h-1.5 rounded-full bg-green-500" />
              Signed in
            </div>
          </div>
        </motion.div>
      )}

      {/* Other settings options */}
      {[
        { icon: Shield, title: "Privacy & Security", desc: "Data handling and export options" },
        { icon: Bell, title: "Notifications", desc: "Reminder and insight alerts" },
        { icon: Palette, title: "Appearance", desc: "Theme and display preferences" },
      ].map((item, i) => (
        <motion.div
          key={item.title}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: (i + 1) * 0.1 }}
          className="bg-card rounded-xl p-5 shadow-soft border border-border flex items-center gap-4 cursor-pointer hover:shadow-elevated transition-shadow"
        >
          <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center">
            <item.icon className="w-5 h-5 text-primary" />
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">{item.title}</p>
            <p className="text-xs text-muted-foreground">{item.desc}</p>
          </div>
        </motion.div>
      ))}
    </div>
  );
};

export default SettingsPage;
