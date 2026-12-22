
import { createFileRoute } from "@tanstack/react-router"
import { useEffect, useMemo, useRef, useState } from "react"
import {
    BookOpen,
    Clock3,
    FileText,
    Upload,
    Plus,
    Search,
    MoreHorizontal,
    CheckCircle2,
    FileUp,
    X,
    Loader2,
    RefreshCw,
} from "lucide-react"

import { ExamsService } from "@/client"
import type { ExamPublic } from "@/client"
import { Button } from "@/components/ui/button"
import {
    Card,
    CardContent,
    CardHeader,
    CardTitle,
} from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import useAuth from "@/hooks/useAuth"
import StudentExamsPage from "@/components/Exams/StudentExamsPage"

export const Route = createFileRoute("/_layout/exams")({
    component: ExamsPage,
})

function ExamsPage() {
    const { user } = useAuth()
    if (user?.role === "student") return <StudentExamsPage />

    const fileInputRef = useRef<HTMLInputElement>(null)

    const [exams, setExams] = useState<ExamPublic[]>([])
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState("")
    const [search, setSearch] = useState("")
    const [selectedFile, setSelectedFile] = useState<File | null>(null)
    const [analyzing, setAnalyzing] = useState(false)
    const [analysisResult, setAnalysisResult] = useState<{
        success: boolean
        filename: string
        student_id: string
        paragraph_count: number
        table_count: number
        content: string
        message: string
    } | null>(null)

    const fetchExams = async () => {
        setLoading(true)
        setError("")

        try {
            const response = await ExamsService.readExams()

            setExams(response.data.data ?? [])
        } catch (err) {
            console.error("Fetch exams error:", err)
            setError("Không thể tải danh sách đề thi. Vui lòng thử lại.")
        } finally {
            setLoading(false)
        }
    }

    useEffect(() => {
        void fetchExams()
    }, [])

    const filteredExams = useMemo(() => {
        return exams.filter((exam) =>
            exam.title.toLowerCase().includes(search.toLowerCase()),
        )
    }, [exams, search])

    const publishedCount = exams.filter(
        (exam) => exam.status === "published",
    ).length

    const handleFileChange = (file?: File) => {
        if (!file) return

        if (!file.name.toLowerCase().endsWith(".docx")) {
            alert("Vui lòng chọn file Word có định dạng .docx")
            return
        }

        if (file.size > 20 * 1024 * 1024) {
            alert("Dung lượng file không được vượt quá 20 MB")
            return
        }

        setSelectedFile(file)
    }

    const handleAnalyzeWord = async () => {
        if (!selectedFile) return

        setAnalyzing(true)
        setAnalysisResult(null)

        try {
            const formData = new FormData()
            formData.append("file", selectedFile)

            const token = localStorage.getItem("access_token")

            const response = await fetch(
                "http://127.0.0.1:8000/api/v1/exams/analyze-word",
                {
                    method: "POST",
                    headers: {
                        Authorization: `Bearer ${token}`,
                    },
                    body: formData,
                },
            )

            const responseText = await response.text()

            let result

            try {
                result = JSON.parse(responseText)
            } catch {
                throw new Error(
                    `Backend trả về dữ liệu không hợp lệ. HTTP ${response.status}: ${responseText.slice(0, 300) || "(empty response)"}`,
                )
            }

            if (!response.ok) {
                throw new Error(
                    result.detail || "Không thể phân tích file Word",
                )
            }

            setAnalysisResult(result)

            alert("Phân tích file Word thành công!")
        } catch (err) {
            console.error("Analyze Word error:", err)

            alert(
                err instanceof Error
                    ? err.message
                    : "Có lỗi xảy ra khi phân tích file",
            )
        } finally {
            setAnalyzing(false)
        }
    }
    const getStatus = (status: string) => {
        switch (status) {
            case "published":
                return {
                    label: "Đã xuất bản",
                    className: "bg-green-500/10 text-green-600",
                }
            case "draft":
                return {
                    label: "Bản nháp",
                    className: "bg-yellow-500/10 text-yellow-600",
                }
            default:
                return {
                    label: status,
                    className: "bg-muted text-muted-foreground",
                }
        }
    }

    return (
        <div className="space-y-8 p-6 md:p-8">
            <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
                <div>
                    <h1 className="text-3xl font-bold tracking-tight">
                        Quản lý đề thi
                    </h1>
                    <p className="mt-2 text-muted-foreground">
                        Quản lý đề thi TOEIC Reading và ngân hàng câu hỏi.
                    </p>
                </div>

                <Button>
                    <Plus className="mr-2 h-4 w-4" />
                    Tạo đề thi mới
                </Button>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Card>
                    <CardContent className="flex items-center justify-between p-6">
                        <div>
                            <p className="text-sm text-muted-foreground">Tổng đề thi</p>
                            <h2 className="mt-2 text-3xl font-bold">{exams.length}</h2>
                        </div>
                        <BookOpen className="h-8 w-8 text-blue-500" />
                    </CardContent>
                </Card>

                <Card>
                    <CardContent className="flex items-center justify-between p-6">
                        <div>
                            <p className="text-sm text-muted-foreground">Đề đã xuất bản</p>
                            <h2 className="mt-2 text-3xl font-bold">{publishedCount}</h2>
                        </div>
                        <CheckCircle2 className="h-8 w-8 text-green-500" />
                    </CardContent>
                </Card>

                <Card>
                    <CardContent className="flex items-center justify-between p-6">
                        <div>
                            <p className="text-sm text-muted-foreground">
                                Tổng câu hỏi
                            </p>
                            <h2 className="mt-2 text-3xl font-bold">
                                {exams.reduce(
                                    (total, exam) => total + (exam.question_count ?? 0),
                                    0,
                                )}
                            </h2>
                        </div>
                        <FileText className="h-8 w-8 text-purple-500" />
                    </CardContent>
                </Card>

                <Card>
                    <CardContent className="flex items-center justify-between p-6">
                        <div>
                            <p className="text-sm text-muted-foreground">Thời gian thi</p>
                            <h2 className="mt-2 text-3xl font-bold">75 phút</h2>
                        </div>
                        <Clock3 className="h-8 w-8 text-orange-500" />
                    </CardContent>
                </Card>
            </div>

            <Card>
                <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                        <Upload className="h-5 w-5" />
                        Nhập đề thi từ file Word
                    </CardTitle>
                    <p className="text-sm text-muted-foreground">
                        Tải lên file Word đã gắn mã sinh viên để hệ thống phân tích.
                    </p>
                </CardHeader>

                <CardContent>
                    <div
                        className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-10 text-center transition hover:bg-muted/50"
                        onClick={() => fileInputRef.current?.click()}
                        onDragOver={(event) => event.preventDefault()}
                        onDrop={(event) => {
                            event.preventDefault()
                            handleFileChange(event.dataTransfer.files[0])
                        }}
                    >
                        <FileUp className="mb-4 h-12 w-12 text-muted-foreground" />
                        <h3 className="font-semibold">Kéo thả file Word vào đây</h3>
                        <p className="mt-2 text-sm text-muted-foreground">
                            Hoặc nhấn để chọn file từ máy tính
                        </p>
                        <p className="mt-2 text-xs text-muted-foreground">
                            Hỗ trợ .docx · Tối đa 20 MB
                        </p>

                        <input
                            ref={fileInputRef}
                            type="file"
                            accept=".docx"
                            className="hidden"
                            onChange={(event) =>
                                handleFileChange(event.target.files?.[0])
                            }
                        />
                    </div>

                    {selectedFile && (
                        <div className="mt-4 flex items-center justify-between rounded-lg border p-4">
                            <div className="flex items-center gap-3">
                                <FileText className="h-8 w-8 text-blue-500" />
                                <div>
                                    <p className="font-medium">{selectedFile.name}</p>
                                    <p className="text-sm text-muted-foreground">
                                        {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                                    </p>
                                </div>
                            </div>

                            <Button
                                variant="ghost"
                                size="icon"
                                onClick={() => setSelectedFile(null)}
                            >
                                <X className="h-4 w-4" />
                            </Button>
                        </div>
                    )}

                    <div className="mt-4 flex justify-end">
                        <Button
                            disabled={!selectedFile || analyzing}
                            onClick={() => void handleAnalyzeWord()}
                        >
                            {analyzing ? (
                                <>
                                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                                    Đang phân tích...
                                </>
                            ) : (
                                <>
                                    <Upload className="mr-2 h-4 w-4" />
                                    Phân tích đề thi
                                </>
                            )}
                        </Button>
                    </div>
                    {analysisResult && (
                        <div className="mt-6 space-y-4 rounded-xl border p-5">
                            <div className="flex items-center gap-2">
                                <CheckCircle2 className="h-5 w-5 text-green-500" />
                                <h3 className="font-semibold">
                                    Phân tích file Word thành công
                                </h3>
                            </div>

                            <div className="grid gap-3 sm:grid-cols-3">
                                <div className="rounded-lg bg-muted p-4">
                                    <p className="text-sm text-muted-foreground">
                                        Mã sinh viên
                                    </p>
                                    <p className="mt-1 font-bold">
                                        {analysisResult.student_id}
                                    </p>
                                </div>

                                <div className="rounded-lg bg-muted p-4">
                                    <p className="text-sm text-muted-foreground">
                                        Số đoạn văn
                                    </p>
                                    <p className="mt-1 font-bold">
                                        {analysisResult.paragraph_count}
                                    </p>
                                </div>

                                <div className="rounded-lg bg-muted p-4">
                                    <p className="text-sm text-muted-foreground">
                                        Số bảng
                                    </p>
                                    <p className="mt-1 font-bold">
                                        {analysisResult.table_count}
                                    </p>
                                </div>
                            </div>

                            <div>
                                <h4 className="mb-2 font-medium">Nội dung trích xuất</h4>
                                <pre className="max-h-[500px] overflow-auto whitespace-pre-wrap rounded-lg bg-muted p-4 text-sm">
                                    {analysisResult.content}
                                </pre>
                            </div>
                        </div>
                    )}
                </CardContent>
            </Card>

            <Card>
                <CardHeader>
                    <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
                        <div>
                            <CardTitle>Danh sách đề thi</CardTitle>
                            <p className="mt-1 text-sm text-muted-foreground">
                                Danh sách đề thi lấy từ cơ sở dữ liệu.
                            </p>
                        </div>

                        <div className="flex gap-2">
                            <div className="relative w-full md:w-72">
                                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                                <Input
                                    className="pl-9"
                                    placeholder="Tìm kiếm đề thi..."
                                    value={search}
                                    onChange={(event) => setSearch(event.target.value)}
                                />
                            </div>

                            <Button
                                variant="outline"
                                size="icon"
                                onClick={() => void fetchExams()}
                                disabled={loading}
                            >
                                <RefreshCw className="h-4 w-4" />
                            </Button>
                        </div>
                    </div>
                </CardHeader>

                <CardContent>
                    {loading ? (
                        <div className="flex justify-center py-12">
                            <Loader2 className="h-7 w-7 animate-spin text-muted-foreground" />
                        </div>
                    ) : error ? (
                        <div className="py-10 text-center">
                            <p className="text-sm text-red-500">{error}</p>
                            <Button
                                variant="outline"
                                className="mt-4"
                                onClick={() => void fetchExams()}
                            >
                                Thử lại
                            </Button>
                        </div>
                    ) : filteredExams.length === 0 ? (
                        <div className="py-12 text-center text-muted-foreground">
                            <BookOpen className="mx-auto mb-3 h-10 w-10 opacity-40" />
                            <p>Không tìm thấy đề thi nào.</p>
                        </div>
                    ) : (
                        <div className="overflow-x-auto">
                            <table className="w-full text-sm">
                                <thead>
                                    <tr className="border-b text-left text-muted-foreground">
                                        <th className="p-3">Tên đề thi</th>
                                        <th className="p-3">Thời gian</th>
                                        <th className="p-3">Trạng thái</th>
                                        <th className="p-3 text-right">Thao tác</th>
                                    </tr>
                                </thead>

                                <tbody>
                                    {filteredExams.map((exam) => {
                                        const status = getStatus(exam.status)

                                        return (
                                            <tr key={exam.id} className="border-b">
                                                <td className="p-3 font-medium">
                                                    {exam.title}
                                                    <p className="mt-1 text-xs text-muted-foreground">
                                                        {exam.question_count ?? 0} câu hỏi
                                                        {exam.description ? ` · ${exam.description}` : ""}
                                                    </p>
                                                </td>

                                                <td className="p-3">{exam.duration} phút</td>

                                                <td className="p-3">
                                                    <span
                                                        className={`rounded-full px-3 py-1 text-xs font-medium ${status.className}`}
                                                    >
                                                        {status.label}
                                                    </span>
                                                </td>

                                                <td className="p-3 text-right">
                                                    <Button variant="ghost" size="icon">
                                                        <MoreHorizontal className="h-4 w-4" />
                                                    </Button>
                                                </td>
                                            </tr>
                                        )
                                    })}
                                </tbody>
                            </table>
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    )
}
