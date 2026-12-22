import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useEffect, useMemo, useState } from "react"
import { BookOpen, Clock3, FileText, RefreshCw, Search } from "lucide-react"

import { ExamsService } from "@/client"
import type { ExamPublic } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"

export const Route = createFileRoute("/_layout/student-exams")({
  component: StudentExamsPage,
})

function StudentExamsPage() {
  const [exams, setExams] = useState<ExamPublic[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [search, setSearch] = useState("")
  const [startingExamId, setStartingExamId] = useState<string | null>(null)
  const navigate = useNavigate()

  const loadExams = async () => {
    setLoading(true)
    setError("")
    try {
      const response = await ExamsService.readExams()
      setExams(response.data.data ?? [])
    } catch (err) {
      console.error("Load student exams error:", err)
      setError("Không thể tải danh sách đề thi. Vui lòng kiểm tra kết nối và thử lại.")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadExams()
  }, [])

  const startExam = async (examId: string) => {
    setStartingExamId(examId)
    try {
      const response = await ExamsService.startExam({ path: { exam_id: examId } })
      const attempt = response.data
      await navigate({ to: "/student-exam", search: { examId, attemptId: attempt.id } })
    } catch (err: any) {
      console.error("Start exam error:", err)
      const detail = err?.body?.detail || err?.message
      setError(detail?.includes("active attempt") ? "Bạn đã có một lượt thi đang làm. Hãy tải lại trang hoặc tiếp tục lượt thi hiện tại." : "Không thể bắt đầu bài thi. Vui lòng thử lại.")
    } finally {
      setStartingExamId(null)
    }
  }

  const filteredExams = useMemo(() => {
    const keyword = search.trim().toLocaleLowerCase("vi-VN")
    return exams.filter((exam) => exam.title.toLocaleLowerCase("vi-VN").includes(keyword))
  }, [exams, search])

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6">
      <section className="rounded-2xl border bg-gradient-to-br from-primary/10 via-background to-background p-6 md:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="mb-2 text-sm font-medium text-primary">TOEIC READING PRACTICE</p>
            <h1 className="text-2xl font-bold tracking-tight md:text-3xl">Bài thi của tôi</h1>
            <p className="mt-2 max-w-2xl text-sm text-muted-foreground md:text-base">
              Chọn đề thi đã được giáo viên xuất bản để luyện tập và kiểm tra kỹ năng Reading.
            </p>
          </div>
          <div className="hidden rounded-2xl bg-primary/10 p-4 sm:block">
            <BookOpen className="h-10 w-10 text-primary" />
          </div>
        </div>
      </section>

      <div className="grid gap-3 sm:grid-cols-3">
        <Card>
          <CardContent className="flex items-center gap-3 p-4">
            <div className="rounded-xl bg-primary/10 p-3"><BookOpen className="h-5 w-5 text-primary" /></div>
            <div><p className="text-sm text-muted-foreground">Đề thi khả dụng</p><p className="text-2xl font-bold">{exams.length}</p></div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-3 p-4">
            <div className="rounded-xl bg-blue-500/10 p-3"><FileText className="h-5 w-5 text-blue-500" /></div>
            <div><p className="text-sm text-muted-foreground">Tổng câu hỏi</p><p className="text-2xl font-bold">{exams.reduce((sum, exam) => sum + (exam.question_count ?? 0), 0)}</p></div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center gap-3 p-4">
            <div className="rounded-xl bg-orange-500/10 p-3"><Clock3 className="h-5 w-5 text-orange-500" /></div>
            <div><p className="text-sm text-muted-foreground">Thời gian tiêu chuẩn</p><p className="text-2xl font-bold">75 phút</p></div>
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-semibold">Danh sách đề thi</h2>
          <p className="text-sm text-muted-foreground">Chỉ hiển thị đề thi đã được xuất bản.</p>
        </div>
        <div className="flex gap-2">
          <div className="relative min-w-0 flex-1 sm:w-64">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tìm đề thi..." className="pl-9" />
          </div>
          <Button type="button" variant="outline" size="icon" onClick={() => void loadExams()} disabled={loading} aria-label="Tải lại danh sách">
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2"><Card className="h-36 animate-pulse" /><Card className="h-36 animate-pulse" /></div>
      ) : error ? (
        <Card><CardContent className="space-y-3 p-6 text-center"><p className="text-sm text-destructive">{error}</p><Button onClick={() => void loadExams()}>Thử lại</Button></CardContent></Card>
      ) : filteredExams.length === 0 ? (
        <Card><CardContent className="p-10 text-center"><BookOpen className="mx-auto mb-3 h-9 w-9 text-muted-foreground" /><p className="font-medium">{search ? "Không tìm thấy đề thi phù hợp" : "Chưa có đề thi được xuất bản"}</p><p className="mt-1 text-sm text-muted-foreground">{search ? "Thử tìm bằng từ khóa khác." : "Đề thi sẽ xuất hiện tại đây sau khi giáo viên xuất bản."}</p></CardContent></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filteredExams.map((exam) => (
            <Card key={exam.id} className="transition-shadow hover:shadow-md">
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <CardTitle className="text-lg">{exam.title}</CardTitle>
                    <CardDescription className="mt-2 line-clamp-2">{exam.description || "Đề thi TOEIC Reading"}</CardDescription>
                  </div>
                  <span className="shrink-0 rounded-full bg-green-500/10 px-2.5 py-1 text-xs font-medium text-green-600">Đã xuất bản</span>
                </div>
              </CardHeader>
              <CardContent>
                <div className="flex flex-wrap gap-x-5 gap-y-2 border-t pt-4 text-sm text-muted-foreground">
                  <span className="inline-flex items-center gap-1.5"><FileText className="h-4 w-4" />{exam.question_count ?? 0} câu hỏi</span>
                  <span className="inline-flex items-center gap-1.5"><Clock3 className="h-4 w-4" />{exam.duration} phút</span>
                </div>
                <Button className="mt-5 w-full" onClick={() => void startExam(exam.id)} disabled={startingExamId !== null}>
                  {startingExamId === exam.id ? "Đang tạo lượt thi..." : "Bắt đầu thi"}
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
