from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Choice, Course, Enrollment, Submission


@login_required
@require_POST
def submit(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    enrollment = get_object_or_404(Enrollment, user=request.user, course=course)

    try:
        choice_ids = {int(value) for value in request.POST.getlist("choice")}
    except (TypeError, ValueError):
        return HttpResponseBadRequest("Invalid choice.")

    choices = Choice.objects.filter(pk__in=choice_ids, question__course=course)
    if choices.count() != len(choice_ids):
        return HttpResponseBadRequest("One or more choices do not belong to this course.")

    submission = Submission.objects.create(enrollment=enrollment)
    submission.choices.set(choices)
    return redirect("onlinecourse:show_exam_result", course_id=course.id, submission_id=submission.id)


@login_required
def show_exam_result(request, course_id, submission_id):
    course = get_object_or_404(Course, pk=course_id)
    submission = get_object_or_404(
        Submission,
        pk=submission_id,
        enrollment__user=request.user,
        enrollment__course=course,
    )

    selected_ids = set(submission.choices.values_list("id", flat=True))
    questions = course.question_set.prefetch_related("choice_set").all()
    total_points = 0
    earned_points = 0
    results = []

    for question in questions:
        choices = list(question.choice_set.all())
        question_choice_ids = {choice.id for choice in choices}
        selected = selected_ids & question_choice_ids
        correct = {choice.id for choice in choices if choice.is_correct}
        is_correct = bool(correct) and selected == correct
        total_points += question.grade
        if is_correct:
            earned_points += question.grade
        results.append({
            "question": question,
            "selected_choices": [choice for choice in choices if choice.id in selected],
            "correct_choices": [choice for choice in choices if choice.id in correct],
            "is_correct": is_correct,
        })

    score = (earned_points / total_points * 100) if total_points else 0
    return render(request, "onlinecourse/exam_result_bootstrap.html", {
        "course": course,
        "submission": submission,
        "questions": questions,
        "results": results,
        "earned_points": earned_points,
        "total_points": total_points,
        "score": score,
        "grade": score,
        "passed": total_points > 0 and score >= 70,
    })