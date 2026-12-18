from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST, require_http_methods

from core.constants import POSTS_BY_PAGE

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post, User


def filtered_select_posts(posts, viewer=None):
    visible = Q(
        is_published=True,
        pub_date__lte=now(),
        category__is_published=True,
    )
    if viewer is not None and viewer.is_authenticated:
        visible |= Q(author=viewer)
    return posts.select_related('author', 'category', 'location').filter(
        visible
    )


def paginate_posts(request, posts):
    posts = posts.annotate(comment_count=Count('comments')).order_by(
        '-pub_date', '-pk'
    )
    return Paginator(posts, POSTS_BY_PAGE).get_page(request.GET.get('page'))


def get_visible_post(request, post_id):
    return get_object_or_404(
        filtered_select_posts(Post.objects, viewer=request.user),
        pk=post_id,
    )


def render_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post,
        'form': form,
        'comments': post.comments.select_related('author'),
    })


def index(request):
    return render(request, 'blog/index.html', {
        'page_obj': paginate_posts(
            request, filtered_select_posts(Post.objects)
        ),
    })


def post_detail(request, post_id):
    post = get_visible_post(request, post_id)
    return render_post(request, post, CommentForm())


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True,
    )
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': paginate_posts(
            request, filtered_select_posts(category.posts)
        ),
    })


def profile(request, username):
    user = get_object_or_404(User, username=username)
    posts = filtered_select_posts(user.posts, viewer=request.user)
    return render(request, 'blog/profile.html', {
        'profile': user,
        'page_obj': paginate_posts(request, posts),
    })


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def edit_profile(request):
    form = ProfileForm(
        request.POST if request.method == 'POST' else None,
        instance=request.user,
    )
    if form.is_valid():
        user = form.save()
        return redirect('blog:profile', username=user.username)
    return render(request, 'blog/user.html', {'form': form})


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def create_post(request):
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES or None,
    )
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    form = PostForm(
        request.POST if request.method == 'POST' else None,
        request.FILES or None,
        instance=post,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def delete_post(request, post_id):
    post = get_object_or_404(Post.objects.select_related('location'),
                             pk=post_id)
    if post.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_visible_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render_post(request, post, form)


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def edit_comment(request, post_id, comment_id):
    post = get_visible_post(request, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(
        request.POST if request.method == 'POST' else None,
        instance=comment,
    )
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
        'form': form,
    })


@login_required
@require_http_methods(['GET', 'HEAD', 'POST'])
def delete_comment(request, post_id, comment_id):
    post = get_visible_post(request, post_id)
    comment = get_object_or_404(Comment, pk=comment_id, post=post)
    if comment.author_id != request.user.pk:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {'comment': comment})
