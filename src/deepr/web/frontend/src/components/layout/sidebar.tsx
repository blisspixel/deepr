import { Link, useLocation } from 'react-router'
import {
  LayoutDashboard,
  Search,
  FileText,
  Users,
  DollarSign,
  BarChart3,
  Settings,
  HelpCircle,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'
import { DeeprLogo } from '@/components/brand/deepr-logo'
import { useUIStore } from '@/stores/ui-store'
import { useNotificationStore } from '@/stores/notification-store'
import { Badge } from '@/components/ui/badge'
import { Separator } from '@/components/ui/separator'
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip'

interface NavItem {
  path: string
  label: string
  icon: LucideIcon
  badge?: number
}

const mainNavItems: NavItem[] = [
  { path: '/', label: 'Overview', icon: LayoutDashboard },
  { path: '/research', label: 'Research', icon: Search },
  { path: '/results', label: 'Results', icon: FileText },
  { path: '/experts', label: 'Experts', icon: Users },
  { path: '/costs', label: 'Costs', icon: DollarSign },
  { path: '/models', label: 'Models', icon: BarChart3 },
]

const bottomNavItems: NavItem[] = [
  { path: '/help', label: 'Help', icon: HelpCircle },
  { path: '/settings', label: 'Settings', icon: Settings },
]

const focusRing = 'focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1'

function NavLink({
  item,
  isActive,
  collapsed,
  onClick,
}: {
  item: NavItem
  isActive: boolean
  collapsed: boolean
  onClick?: () => void
}) {
  const Icon = item.icon

  const linkContent = (
    <Link
      to={item.path}
      onClick={onClick}
      aria-label={collapsed ? item.label : undefined}
      aria-current={isActive ? 'page' : undefined}
      className={cn(
        'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
        'hover:bg-sidebar-accent hover:text-sidebar-accent-foreground',
        focusRing,
        isActive
          ? 'bg-sidebar-accent text-sidebar-accent-foreground'
          : 'text-sidebar-foreground/70',
        collapsed && 'justify-center px-2'
      )}
    >
      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
      {!collapsed && (
        <>
          <span className="flex-1">{item.label}</span>
          {item.badge !== undefined && item.badge > 0 && (
            <Badge variant="destructive" className="h-5 min-w-5 px-1.5 text-[10px]">
              {item.badge}
            </Badge>
          )}
        </>
      )}
      {collapsed && item.badge !== undefined && item.badge > 0 && (
        <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-destructive" />
      )}
    </Link>
  )

  if (collapsed) {
    return (
      <Tooltip delayDuration={0}>
        <TooltipTrigger asChild>
          <div className="relative">{linkContent}</div>
        </TooltipTrigger>
        <TooltipContent side="right" className="flex items-center gap-2">
          {item.label}
          {item.badge !== undefined && item.badge > 0 && (
            <Badge variant="destructive" className="h-5 min-w-5 px-1.5 text-[10px]">
              {item.badge}
            </Badge>
          )}
        </TooltipContent>
      </Tooltip>
    )
  }

  return linkContent
}

export default function Sidebar({ mobile }: { mobile?: boolean }) {
  const location = useLocation()
  const { sidebarCollapsed, toggleSidebar, setMobileMenuOpen } = useUIStore()
  const closeMobile = mobile ? () => setMobileMenuOpen(false) : undefined
  const { failedJobCount } = useNotificationStore()

  // In mobile mode, always show expanded (not collapsed)
  const collapsed = mobile ? false : sidebarCollapsed

  // Attach badge counts to nav items
  const mainItems = mainNavItems.map((item) => {
    if (item.path === '/results' && failedJobCount > 0) {
      return { ...item, badge: failedJobCount }
    }
    return item
  })

  const isActivePath = (path: string) => {
    if (path === '/') return location.pathname === '/'
    return location.pathname === path || location.pathname.startsWith(`${path}/`)
  }

  return (
    <TooltipProvider>
      <aside
        aria-label="Sidebar"
        className={cn(
          'flex h-full flex-col border-r bg-sidebar transition-all duration-200',
          mobile ? 'w-full border-r-0' : collapsed ? 'w-14' : 'w-56'
        )}
      >
        {/* Logo */}
        <div
          className={cn(
            'flex h-14 items-center border-b px-3',
            collapsed && !mobile ? 'justify-center' : 'gap-2'
          )}
        >
          <Link
            to="/"
            onClick={closeMobile}
            aria-label="Deepr home"
            className={cn('flex items-center text-sidebar-foreground', focusRing, 'rounded-md')}
          >
            <DeeprLogo collapsed={collapsed && !mobile} />
          </Link>
        </div>

        {/* Main navigation */}
        <nav aria-label="Main navigation" className="flex-1 space-y-1 p-2">
          {mainItems.map((item) => (
            <NavLink
              key={item.path}
              item={item}
              isActive={isActivePath(item.path)}
              collapsed={collapsed}
              onClick={closeMobile}
            />
          ))}
        </nav>

        {/* Bottom section */}
        <div className="p-2">
          <Separator className="mb-2" />
          {bottomNavItems.map((item) => (
            <NavLink
              key={item.path}
              item={item}
              isActive={isActivePath(item.path)}
              collapsed={collapsed}
              onClick={closeMobile}
            />
          ))}

          {/* Collapse toggle (desktop only) */}
          {!mobile && (
            <>
              <Separator className="my-2" />
              {collapsed ? (
                <Tooltip delayDuration={0}>
                  <TooltipTrigger asChild>
                    <button
                      onClick={toggleSidebar}
                      aria-label="Expand sidebar"
                      aria-expanded={false}
                      className={cn(
                        'flex w-full items-center justify-center rounded-md px-2 py-2 text-sm font-medium text-sidebar-foreground/70 transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground',
                        focusRing
                      )}
                    >
                      <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </TooltipTrigger>
                  <TooltipContent side="right">Expand sidebar</TooltipContent>
                </Tooltip>
              ) : (
                <button
                  onClick={toggleSidebar}
                  aria-label="Collapse sidebar"
                  aria-expanded={true}
                  className={cn(
                    'flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-sidebar-foreground/70 transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground',
                    focusRing
                  )}
                >
                  <PanelLeftClose className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Collapse</span>
                </button>
              )}
            </>
          )}
        </div>
      </aside>
    </TooltipProvider>
  )
}
