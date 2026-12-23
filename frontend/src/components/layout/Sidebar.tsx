import {
  Sparkles,
  Library,
  Scissors,
  Combine,
  MonitorUp,
  BookOpen,
  LayoutDashboard,
  FolderPlus,
  ListChecks,
  Cable,
  Settings,
} from 'lucide-react'

interface Props {
  activeTab: string
  setActiveTab: (tab: string) => void
  activeJobs: number
}

export function Sidebar({ activeTab, setActiveTab, activeJobs }: Props) {
  const primary = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'master_ingest', label: 'Master Ingest', icon: FolderPlus },
    { id: 'cut', label: 'Cut & Trim', icon: Scissors },
    { id: 'magic', label: 'Magic Tools', icon: Sparkles },
    { id: 'process', label: 'Process', icon: Combine },
    { id: 'export', label: 'Export', icon: MonitorUp },
    { id: 'templates', label: 'Templates', icon: Library },
  ]
  const secondary = [
    { id: 'jobs', label: 'Jobs & Results', icon: ListChecks },
    { id: 'connections', label: 'Connections', icon: Cable },
    { id: 'manual', label: 'User Manual', icon: BookOpen },
    { id: 'settings', label: 'Settings', icon: Settings },
  ]

  return (
    <aside className="app-sidebar">
      <div className="app-brand">
        <img src="/logo.jpg" alt="" />
        <div>
          <h1>Clip Assassin</h1>
          <p>for DaVinci Resolve</p>
        </div>
      </div>

      <nav aria-label="Main navigation">
        {[primary, secondary].map((group, index) => (
          <div className={`sidebar-group ${index ? 'secondary' : ''}`} key={index}>
            {group.map((item) => (
              <button
                type="button"
                key={item.id}
                aria-current={activeTab === item.id ? 'page' : undefined}
                onClick={() => setActiveTab(item.id)}
                className={activeTab === item.id ? 'selected' : ''}
              >
                <item.icon size={19} />
                <span>{item.label}</span>
                {item.id === 'jobs' && activeJobs > 0 && (
                  <span className="sidebar-count">{activeJobs}</span>
                )}
              </button>
            ))}
          </div>
        ))}
      </nav>

      <div className="sidebar-bottom">
        <button type="button" onClick={() => setActiveTab('jobs')} className="sidebar-job-status">
          <span className={activeJobs ? 'busy' : ''} />
          {activeJobs ? `${activeJobs} active ${activeJobs === 1 ? 'job' : 'jobs'}` : 'No active jobs'}
        </button>
        <small>v3.0.0 · By Zabid Al Muttaki</small>
      </div>
    </aside>
  )
}
