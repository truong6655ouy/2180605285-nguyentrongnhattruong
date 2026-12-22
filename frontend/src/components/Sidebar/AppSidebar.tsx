
import {
  BookOpen,
  FileText,
  Home,
  Users,
  ClipboardList,
} from "lucide-react"

import { SidebarAppearance } from "@/components/Common/Appearance"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { type Item, Main } from "./Main"
import { User } from "./User"

const baseItems: Item[] = [
  {
    icon: Home,
    title: "Dashboard",
    path: "/",
  },
]

export function AppSidebar() {
  const { user: currentUser } = useAuth()

  const isTeacher =
    currentUser?.role === "teacher" || currentUser?.is_superuser

  const items: Item[] = isTeacher
    ? [
        ...baseItems,
        {
          icon: BookOpen,
          title: "Quản lý đề thi",
          path: "/exams",
        },
        {
          icon: FileText,
          title: "Ngân hàng câu hỏi",
          path: "/questions",
        },
        {
          icon: ClipboardList,
          title: "Kết quả thi",
          path: "/results",
        },
        ...(currentUser?.is_superuser
          ? [
              {
                icon: Users,
                title: "Quản lý tài khoản",
                path: "/admin",
              },
            ]
          : []),
      ]
    : [
        ...baseItems,
        {
          icon: BookOpen,
          title: "Bài thi",
          path: "/student-exams",
        },
      ]

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>

      <SidebarContent>
        <Main items={items} />
      </SidebarContent>

      <SidebarFooter>
        <SidebarAppearance />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
