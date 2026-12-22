import { useEffect, useMemo, useState } from "react"
import { useNavigate } from "@tanstack/react-router"
import { BookOpen, Clock3, FileQuestion, Loader2, Search, RefreshCw, Play } from "lucide-react"
import { ExamsService, type ExamPublic } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"

const API = "http://127.0.0.1:8000/api/v1"
async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem("access_token")
  const response = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}`, ...init.headers } })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || `HTTP ${response.status}`)
  return data as T
}
type Attempt = { id: string }

export default function StudentExamsPage() {
  const navigate = useNavigate()
  const [exams, setExams] = useState<ExamPublic[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [search, setSearch] = useState("")
  const [starting, setStarting] = useState<string | null>(null)
  const loadExams = async () => { setLoading(true); setError(""); try { const response = await ExamsService.readExams({ query: { skip: 0, limit: 100 } }); setExams(response.data.data ?? []) } catch (err) { setError(err instanceof Error ? err.message : "Không thể tải danh sách đề thi") } finally { setLoading(false) } }
  useEffect(() => { void loadExams() }, [])
  const filtered = useMemo(() => { const key = search.trim().toLocaleLowerCase("vi"); return exams.filter(e => `${e.title} ${e.description ?? ""}`.toLocaleLowerCase("vi").includes(key)) }, [exams, search])
  const start = async (exam: ExamPublic) => {
    setStarting(exam.id)
    try {
      let attempt: Attempt
      try { attempt = await api<Attempt>(`/exams/${exam.id}/start`, { method: "POST" }) }
      catch (error) {
        // If a previous attempt is still active, resume it instead of creating another one.
        const active = await api<Attempt>(`/exams/${exam.id}/active-attempt`)
        attempt = active
      }
      await navigate({ to: "/exam/$attemptId", params: { attemptId: attempt.id } })
    } catch (err) { setError(err instanceof Error ? err.message : "Không thể bắt đầu bài thi") }
    finally { setStarting(null) }
  }
  return <div className="space-y-7">
    <section className="rounded-2xl bg-gradient-to-r from-slate-900 to-slate-700 px-6 py-8 text-white md:px-8"><p className="text-sm font-medium text-slate-300">TOEIC READING PRACTICE</p><h1 className="mt-2 text-3xl font-bold tracking-tight">Bài thi của tôi</h1><p className="mt-2 max-w-2xl text-sm text-slate-300">Chọn đề thi đã xuất bản để bắt đầu hoặc tiếp tục lượt thi đang làm.</p></section>
    <div className="grid gap-4 sm:grid-cols-3"><Card><CardContent className="flex items-center gap-4 p-5"><BookOpen className="h-6 w-6 text-blue-600"/><div><p className="text-sm text-muted-foreground">Đề thi khả dụng</p><p className="text-2xl font-bold">{exams.length}</p></div></CardContent></Card><Card><CardContent className="flex items-center gap-4 p-5"><FileQuestion className="h-6 w-6 text-violet-600"/><div><p className="text-sm text-muted-foreground">Tổng câu hỏi</p><p className="text-2xl font-bold">{exams.reduce((n,e)=>n+(e.question_count??0),0)}</p></div></CardContent></Card><Card><CardContent className="flex items-center gap-4 p-5"><Clock3 className="h-6 w-6 text-orange-600"/><div><p className="text-sm text-muted-foreground">Thời lượng chuẩn</p><p className="text-2xl font-bold">75 phút</p></div></CardContent></Card></div>
    <section className="space-y-4"><div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center"><div><h2 className="text-xl font-semibold">Danh sách đề thi</h2><p className="text-sm text-muted-foreground">Chỉ hiển thị đề thi đã xuất bản.</p></div><div className="flex gap-2"><div className="relative w-full sm:w-64"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"/><Input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Tìm đề thi..." className="pl-9"/></div><Button variant="outline" size="icon" onClick={()=>void loadExams()}><RefreshCw className="h-4 w-4"/></Button></div></div>
    {loading ? <div className="flex justify-center rounded-xl border py-16"><Loader2 className="h-7 w-7 animate-spin"/></div> : error ? <Card><CardContent className="py-10 text-center text-destructive">{error}<div className="mt-3"><Button variant="outline" onClick={()=>void loadExams()}>Thử lại</Button></div></CardContent></Card> : filtered.length===0 ? <Card><CardContent className="py-14 text-center text-muted-foreground">Chưa có đề thi phù hợp.</CardContent></Card> : <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{filtered.map(exam=><Card key={exam.id} className="flex h-full flex-col"><CardHeader><span className="w-fit rounded-full bg-green-500/10 px-2.5 py-1 text-xs font-medium text-green-700">Đã xuất bản</span><CardTitle className="text-lg">{exam.title}</CardTitle><CardDescription>{exam.description || "Bài thi TOEIC Reading."}</CardDescription></CardHeader><CardContent className="mt-auto space-y-4"><div className="flex gap-4 text-sm text-muted-foreground"><span className="flex items-center gap-1"><FileQuestion className="h-4 w-4"/>{exam.question_count ?? 0} câu</span><span className="flex items-center gap-1"><Clock3 className="h-4 w-4"/>{exam.duration} phút</span></div><Button className="w-full" disabled={starting===exam.id} onClick={()=>void start(exam)}>{starting===exam.id?<Loader2 className="mr-2 h-4 w-4 animate-spin"/>:<Play className="mr-2 h-4 w-4"/>}Bắt đầu làm bài</Button></CardContent></Card>)}</div>}</section>
  </div>
}
