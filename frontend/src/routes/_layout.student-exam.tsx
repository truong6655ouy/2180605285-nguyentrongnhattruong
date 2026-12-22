import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useEffect, useMemo, useState } from "react"
import { ArrowLeft, CheckCircle2, ChevronLeft, ChevronRight, Clock3, Send } from "lucide-react"
import { ExamsService } from "@/client"
import type { ExamPublic, QuestionDetailPublic, QuestionPublic } from "@/client"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"

export const Route = createFileRoute("/_layout/student-exam")({
  validateSearch: (search: Record<string, unknown>) => ({ examId: String(search.examId ?? ""), attemptId: String(search.attemptId ?? "") }),
  component: StudentExamPage,
})

function StudentExamPage() {
  const { examId, attemptId } = Route.useSearch()
  const navigate = useNavigate()
  const [exam, setExam] = useState<ExamPublic | null>(null)
  const [questions, setQuestions] = useState<QuestionPublic[]>([])
  const [details, setDetails] = useState<Record<string, QuestionDetailPublic>>({})
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [index, setIndex] = useState(0)
  const [secondsLeft, setSecondsLeft] = useState(0)
  const [busy, setBusy] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    let alive = true
    const load = async () => {
      try {
        const [examRes, questionRes] = await Promise.all([
          ExamsService.readExam({ path: { exam_id: examId } }),
          ExamsService.readQuestions({ path: { exam_id: examId }, query: { skip: 0, limit: 200 } }),
        ])
        const examData = examRes.data
        const questionData = questionRes.data.data ?? []
        const detailPairs = await Promise.all(questionData.map(async (q) => {
          const result = await ExamsService.readQuestionDetail({ path: { question_id: q.id } })
          return [q.id, result.data] as const
        }))
        if (!alive) return
        setExam(examData)
        setQuestions(questionData)
        setDetails(Object.fromEntries(detailPairs))
        setSecondsLeft(Math.max(0, (examData.duration ?? 75) * 60))
      } catch (e) {
        console.error(e)
        if (alive) setError("Không thể tải nội dung bài thi. Vui lòng quay lại danh sách và thử lại.")
      } finally { if (alive) setBusy(false) }
    }
    void load()
    return () => { alive = false }
  }, [examId])

  useEffect(() => {
    if (busy || secondsLeft <= 0) return
    const timer = window.setInterval(() => setSecondsLeft((s) => Math.max(0, s - 1)), 1000)
    return () => window.clearInterval(timer)
  }, [busy, secondsLeft > 0])

  const current = questions[index]
  const currentDetail = current ? details[current.id] : undefined
  const timeText = useMemo(() => `${String(Math.floor(secondsLeft / 60)).padStart(2, "0")}:${String(secondsLeft % 60).padStart(2, "0")}`, [secondsLeft])

  const choose = async (optionId: string) => {
    if (!current || saving) return
    setAnswers((prev) => ({ ...prev, [current.id]: optionId }))
    setSaving(true)
    try {
      await ExamsService.saveAnswer({ path: { attempt_id: attemptId }, body: { question_id: current.id, selected_option_id: optionId } })
    } catch (e) { console.error(e); setError("Không lưu được đáp án. Hãy kiểm tra kết nối mạng.") }
    finally { setSaving(false) }
  }

  const submit = async () => {
    if (!window.confirm("Bạn chắc chắn muốn nộp bài?")) return
    try {
      await ExamsService.submitExam({ path: { attempt_id: attemptId } })
      window.alert("Đã nộp bài thi.")
      await navigate({ to: "/student-exams" })
    } catch (e) { console.error(e); setError("Nộp bài chưa thành công. Vui lòng thử lại.") }
  }

  useEffect(() => { if (!busy && secondsLeft === 0 && questions.length) void submit() }, [secondsLeft, busy])

  if (busy) return <div className="p-8 text-center">Đang tải đề thi...</div>
  if (error && !current) return <Card><CardContent className="p-8 text-center"><p>{error}</p><Button className="mt-4" onClick={() => void navigate({ to: "/student-exams" })}>Quay lại</Button></CardContent></Card>
  if (!exam || !questions.length) return <Card><CardContent className="p-8 text-center">Đề thi hiện chưa có câu hỏi.</CardContent></Card>

  return <div className="mx-auto max-w-5xl space-y-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><Button variant="ghost" size="sm" onClick={() => void navigate({ to: "/student-exams" })}><ArrowLeft className="mr-2 h-4 w-4"/>Danh sách đề</Button><h1 className="mt-2 text-2xl font-bold">{exam.title}</h1><p className="text-sm text-muted-foreground">Câu {index + 1}/{questions.length}</p></div>
      <div className="flex items-center gap-2 rounded-xl border px-4 py-3 font-semibold"><Clock3 className="h-5 w-5"/>{timeText}</div>
    </div>
    {error && <p className="text-sm text-destructive">{error}</p>}
    <Card><CardHeader><CardTitle className="text-lg">Câu {index + 1}</CardTitle></CardHeader><CardContent className="space-y-4">
      <div className="whitespace-pre-wrap leading-7">{currentDetail?.content ?? current?.content ?? "Nội dung câu hỏi chưa có."}</div>
      {currentDetail?.options?.length ? <div className="grid gap-3">{currentDetail.options.map((option) => <button key={option.id} onClick={() => void choose(option.id)} className={`rounded-xl border p-4 text-left transition-colors hover:bg-muted ${answers[current.id] === option.id ? "border-primary bg-primary/10" : ""}`}><span className="mr-3 inline-flex h-7 w-7 items-center justify-center rounded-full border text-sm font-semibold">{option.label}</span>{option.content}</button>)}</div> : <p className="text-sm text-muted-foreground">Câu hỏi này chưa có lựa chọn trả lời.</p>}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t pt-4"><Button variant="outline" disabled={index === 0} onClick={() => setIndex((v) => v - 1)}><ChevronLeft className="mr-1 h-4 w-4"/>Trước</Button><span className="text-sm text-muted-foreground">{Object.keys(answers).length} câu đã trả lời</span><Button disabled={index === questions.length - 1} onClick={() => setIndex((v) => v + 1)}>Tiếp<ChevronRight className="ml-1 h-4 w-4"/></Button></div>
    </CardContent></Card>
    <div className="flex justify-end"><Button onClick={() => void submit()}><Send className="mr-2 h-4 w-4"/>Nộp bài</Button></div>
    <Card><CardContent className="p-4"><p className="mb-3 text-sm font-medium">Đi đến câu hỏi</p><div className="flex flex-wrap gap-2">{questions.map((q, i) => <Button key={q.id} size="sm" variant={index === i ? "default" : answers[q.id] ? "secondary" : "outline"} className="h-9 w-9 p-0" onClick={() => setIndex(i)}>{i + 1}</Button>)}</div></CardContent></Card>
  </div>
}
