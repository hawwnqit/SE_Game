import pygame
import sys

# ─── CONSTANTS ────────────────────────────────────────────────────────────────
SCREEN_WIDTH      = 800
SCREEN_HEIGHT     = 500
FPS               = 60
TITLE             = "Platformer"
WORLD_WIDTH       = 2640

GRAVITY           = 0.6
TERMINAL_VEL      = 20
JUMP_FORCE        = -13
DOUBLE_JUMP_FORCE = -10
PLAYER_SPEED      = 4
COYOTE_TIME       = 8       # frames player can still jump after leaving edge

PLAYER_WIDTH      = 32
PLAYER_HEIGHT     = 40
STARTING_LIVES    = 3
STOMP_SCORE       = 10
STOMP_BOUNCE      = -8
STOMP_ZONE        = 20      # px from enemy top that counts as a stomp

ENEMY_WIDTH       = 32
ENEMY_HEIGHT      = 32
ENEMY_SPEED       = 1.5

BG_COLOR          = (30,  30,  60)
BG_HILL_COLOR     = (45,  55,  80)
PLATFORM_COLOR    = (100, 200, 100)
PLATFORM_BORDER   = (60,  140, 60)
PLAYER_COLOR      = (80,  180, 255)
ENEMY_COLOR       = (220, 80,  80)
GOAL_POLE_COLOR   = (200, 200, 200)
GOAL_FLAG_COLOR   = (255, 215, 0)
GOAL_BASE_COLOR   = (150, 150, 150)
WHITE             = (255, 255, 255)
BLACK             = (0,   0,   0)
TEXT_COLOR        = (255, 255, 255)
LIVES_COLOR       = (255, 100, 100)
HINT_COLOR        = (180, 180, 180)
TITLE_COLOR       = (255, 215, 0)
WIN_COLOR         = (255, 215, 0)
GAMEOVER_COLOR    = (255, 80,  80)
CONTROL_COLOR     = (200, 220, 255)


# ─── CAMERA ───────────────────────────────────────────────────────────────────
class Camera:
    def __init__(self):
        self.offset_x = 0

    def update(self, target):
        self.offset_x = target.rect.centerx - SCREEN_WIDTH // 2
        self.offset_x = max(0, min(self.offset_x, WORLD_WIDTH - SCREEN_WIDTH))

    def apply(self, rect):
        return pygame.Rect(rect.x - self.offset_x, rect.y, rect.width, rect.height)


# ─── PLATFORM ─────────────────────────────────────────────────────────────────
class Platform:
    def __init__(self, x, y, w, h):
        self.rect = pygame.Rect(x, y, w, h)

    def draw(self, surface, camera):
        r = camera.apply(self.rect)
        pygame.draw.rect(surface, PLATFORM_COLOR, r)
        pygame.draw.rect(surface, PLATFORM_BORDER, r, 2)


# ─── GOAL ─────────────────────────────────────────────────────────────────────
class Goal:
    WIDTH  = 40
    HEIGHT = 60

    def __init__(self, x, y):
        self.rect  = pygame.Rect(x, y, self.WIDTH, self.HEIGHT)
        self.timer = 0

    def update(self):
        self.timer += 1

    def draw(self, surface, camera):
        r = camera.apply(self.rect)
        pole_x = r.x + 18
        pygame.draw.rect(surface, GOAL_POLE_COLOR, (pole_x, r.y, 4, 60))
        wave = int(4 * abs(((self.timer % 40) / 20) - 1))
        flag_pts = [
            (pole_x + 4,      r.y),
            (pole_x + 4 + 20, r.y + 10 + wave),
            (pole_x + 4,      r.y + 20),
        ]
        pygame.draw.polygon(surface, GOAL_FLAG_COLOR, flag_pts)
        pygame.draw.rect(surface, GOAL_BASE_COLOR, (r.x + 10, r.y + 56, 20, 8))


# ─── ENEMY ────────────────────────────────────────────────────────────────────
class Enemy:
    def __init__(self, x, y, patrol_left, patrol_right):
        self.rect         = pygame.Rect(x, y, ENEMY_WIDTH, ENEMY_HEIGHT)
        self.patrol_left  = patrol_left
        self.patrol_right = patrol_right
        self.vel_x        = ENEMY_SPEED
        self.alive        = True

    def update(self):
        self.rect.x += self.vel_x
        if self.rect.left <= self.patrol_left or self.rect.right >= self.patrol_right:
            self.vel_x *= -1

    def draw(self, surface, camera):
        if not self.alive:
            return
        r = camera.apply(self.rect)
        pygame.draw.rect(surface, ENEMY_COLOR, r, border_radius=6)
        for ex, ey in ((r.x + 9, r.y + 9), (r.x + 21, r.y + 9)):
            pygame.draw.circle(surface, WHITE, (ex, ey), 5)
            pygame.draw.circle(surface, BLACK, (ex + 1, ey), 2)
        pygame.draw.line(surface, BLACK,
                         (r.x + 8, r.y + 22), (r.x + 24, r.y + 20), 2)


# ─── PLAYER ───────────────────────────────────────────────────────────────────
class Player:
    def __init__(self, x, y):
        self.rect         = pygame.Rect(x, y, PLAYER_WIDTH, PLAYER_HEIGHT)
        self.vel_x        = 0
        self.vel_y        = 0
        self.on_ground    = False
        self.coyote_timer = 0
        self.jumps_left   = 1   # one double-jump available after first jump

    def handle_input(self, keys):
        self.vel_x = 0
        if keys[pygame.K_LEFT]  or keys[pygame.K_a]: self.vel_x = -PLAYER_SPEED
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]: self.vel_x =  PLAYER_SPEED

    def jump(self):
        if self.on_ground or self.coyote_timer > 0:
            self.vel_y        = JUMP_FORCE
            self.on_ground    = False
            self.coyote_timer = 0
            self.jumps_left   = 1   # allow one double-jump
        elif self.jumps_left > 0:
            self.vel_y      = DOUBLE_JUMP_FORCE
            self.jumps_left -= 1

    def _collide(self, platforms):
        # ── Horizontal pass ──────────────────────────────────────────────────
        self.rect.x += self.vel_x
        for p in platforms:
            if self.rect.colliderect(p.rect):
                if self.vel_x > 0: self.rect.right = p.rect.left
                else:              self.rect.left  = p.rect.right

        # ── Vertical pass ────────────────────────────────────────────────────
        was_on_ground  = self.on_ground
        self.on_ground = False
        self.rect.y   += int(self.vel_y)
        for p in platforms:
            if self.rect.colliderect(p.rect):
                if self.vel_y >= 0:
                    self.rect.bottom  = p.rect.top
                    self.vel_y        = 0
                    self.on_ground    = True
                    self.jumps_left   = 1
                    self.coyote_timer = 0
                else:
                    self.rect.top = p.rect.bottom
                    self.vel_y    = 0

        # ── Coyote time ──────────────────────────────────────────────────────
        if was_on_ground and not self.on_ground:
            self.coyote_timer = COYOTE_TIME
        elif self.on_ground:
            self.coyote_timer = 0
        elif self.coyote_timer > 0:
            self.coyote_timer -= 1

    def update(self, platforms):
        self.vel_y = min(self.vel_y + GRAVITY, TERMINAL_VEL)
        self._collide(platforms)

    def draw(self, surface, camera):
        r = camera.apply(self.rect)
        pygame.draw.rect(surface, PLAYER_COLOR, r, border_radius=6)
        for ex, ey in ((r.x + 9, r.y + 11), (r.x + 21, r.y + 11)):
            pygame.draw.circle(surface, WHITE, (ex, ey), 5)
            pygame.draw.circle(surface, BLACK, (ex + 1, ey), 2)
        pygame.draw.arc(surface, BLACK, (r.x + 8, r.y + 22, 16, 10), 3.14, 0, 2)


# ─── LEVEL BUILDER ────────────────────────────────────────────────────────────
def build_level():
    GH = 460    # ground-platform top y
    EH = ENEMY_HEIGHT
    PH = PLAYER_HEIGHT

    platforms = [
        # Ground chunks
        Platform(  0, GH, 300, 20),
        Platform(600, GH, 220, 20),
        Platform(1700, GH, 300, 20),
        # Raised platforms (varying heights & widths)
        Platform( 340, 385, 200, 20),
        Platform( 590, 310, 160, 20),
        Platform( 840, 385, 180, 20),
        Platform(1060, 280, 200, 20),
        Platform(1310, 365, 200, 20),
        Platform(1550, 250, 160, 20),
        Platform(1750, 340, 260, 20),
        Platform(2030, 260, 190, 20),
        Platform(2270, 385, 320, 20),   # final platform
        # Invisible world boundaries
        Platform(-20,  0, 20, SCREEN_HEIGHT + 200),
        Platform(WORLD_WIDTH, 0, 20, SCREEN_HEIGHT + 200),
    ]

    enemies = [
        Enemy( 350, 385 - EH,  340,  539),
        Enemy( 850, 385 - EH,  840, 1019),
        Enemy(1070, 280 - EH, 1060, 1259),
        Enemy(1760, 340 - EH, 1750, 2009),
        Enemy(2290, 385 - EH, 2270, 2589),
    ]

    goal   = Goal(2560, 385 - Goal.HEIGHT)
    player = Player(50, GH - PH)

    return platforms, enemies, goal, player


# ─── GAME ─────────────────────────────────────────────────────────────────────
class Game:
    START    = "start"
    PLAYING  = "playing"
    GAMEOVER = "gameover"
    WIN      = "win"

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock  = pygame.time.Clock()
        self.font_lg = pygame.font.SysFont("Arial", 48, bold=True)
        self.font_md = pygame.font.SysFont("Arial", 28)
        self.font_sm = pygame.font.SysFont("Arial", 20)
        self.state  = self.START
        self.score  = 0
        self.lives  = STARTING_LIVES
        self._init_level()

    def _init_level(self):
        self.platforms, self.enemies, self.goal, self.player = build_level()
        self.camera = Camera()

    def _reset_game(self):
        self.score = 0
        self.lives = STARTING_LIVES
        self._init_level()
        self.state = self.PLAYING

    # ── events ────────────────────────────────────────────────────────────────
    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    self._reset_game(); return

                if self.state == self.START:
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self.state = self.PLAYING

                elif self.state == self.PLAYING:
                    if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                        self.player.jump()

                elif self.state in (self.GAMEOVER, self.WIN):
                    if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self._reset_game()

    # ── update ────────────────────────────────────────────────────────────────
    def update(self):
        self.goal.update()
        if self.state != self.PLAYING:
            return

        keys = pygame.key.get_pressed()
        self.player.handle_input(keys)
        self.player.update(self.platforms)
        self.camera.update(self.player)

        for e in self.enemies:
            if e.alive:
                e.update()

        # Fell off the world
        if self.player.rect.top > SCREEN_HEIGHT + 80:
            self._lose_life(); return

        # Enemy collisions
        for e in self.enemies:
            if not e.alive or not self.player.rect.colliderect(e.rect):
                continue
            if self.player.vel_y > 0 and self.player.rect.bottom <= e.rect.top + STOMP_ZONE:
                e.alive         = False
                self.score     += STOMP_SCORE
                self.player.vel_y = STOMP_BOUNCE
            else:
                self._lose_life(); return

        # Goal reached
        if self.player.rect.colliderect(self.goal.rect):
            self.state = self.WIN

    def _lose_life(self):
        self.lives -= 1
        if self.lives <= 0:
            self.state = self.GAMEOVER
        else:
            self._init_level()

    # ── draw helpers ──────────────────────────────────────────────────────────
    def _overlay(self):
        s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        s.fill((0, 0, 0, 170))
        self.screen.blit(s, (0, 0))

    def _cx(self, surf, y):
        self.screen.blit(surf, (SCREEN_WIDTH // 2 - surf.get_width() // 2, y))

    def _draw_hud(self):
        self.screen.blit(
            self.font_md.render(f"Score: {self.score}", True, TEXT_COLOR), (10, 10))
        lives_str = "Lives: " + "* " * self.lives
        self.screen.blit(
            self.font_md.render(lives_str, True, LIVES_COLOR), (10, 42))
        hint = self.font_sm.render(
            "WASD / Arrows: Move   |   Space / W / Up: Jump & Double-Jump   |   R: Restart",
            True, HINT_COLOR)
        self._cx(hint, SCREEN_HEIGHT - 26)

    def _draw_start(self):
        self.screen.fill(BG_COLOR)
        self._cx(self.font_lg.render("PLATFORMER", True, TITLE_COLOR), 70)
        self._cx(self.font_md.render("A 2D Side-Scrolling Adventure", True, WHITE), 135)
        for i, line in enumerate([
            "Arrow Keys / WASD  -  Move left & right",
            "Space / W / Up     -  Jump",
            "Jump again in air  -  Double Jump",
            "Walk off edge      -  Coyote Time: you can still jump briefly!",
            "Land on enemy top  -  Stomp  (+10 pts)",
            "Reach the FLAG     -  Win!",
        ]):
            self._cx(self.font_sm.render(line, True, CONTROL_COLOR), 200 + i * 30)
        self._cx(self.font_md.render("Press SPACE or ENTER to Start", True, TITLE_COLOR), 405)

    def _draw_gameover(self):
        self._overlay()
        self._cx(self.font_lg.render("GAME  OVER",              True, GAMEOVER_COLOR), 150)
        self._cx(self.font_md.render(f"Final Score: {self.score}", True, WHITE),        230)
        self._cx(self.font_md.render("SPACE / ENTER  or  R  to Restart", True, HINT_COLOR), 295)

    def _draw_win(self):
        self._overlay()
        self._cx(self.font_lg.render("YOU  WIN!",               True, WIN_COLOR),  150)
        self._cx(self.font_md.render(f"Final Score: {self.score}", True, WHITE),    230)
        self._cx(self.font_md.render("SPACE / ENTER  or  R  to Play Again", True, HINT_COLOR), 295)

    # ── main draw ─────────────────────────────────────────────────────────────
    def draw(self):
        if self.state == self.START:
            self._draw_start()
            pygame.display.flip()
            return

        self.screen.fill(BG_COLOR)

        # Decorative scrolling background hills
        cam = self.camera.offset_x
        for i in range(0, WORLD_WIDTH + 200, 200):
            sx = i - cam
            if -200 < sx < SCREEN_WIDTH + 200:
                h = 60 + (i * 37 % 50)
                pygame.draw.polygon(self.screen, BG_HILL_COLOR, [
                    (sx, SCREEN_HEIGHT),
                    (sx + 100, SCREEN_HEIGHT - h),
                    (sx + 200, SCREEN_HEIGHT),
                ])

        for p in self.platforms:
            p.draw(self.screen, self.camera)
        self.goal.draw(self.screen, self.camera)
        for e in self.enemies:
            e.draw(self.screen, self.camera)
        self.player.draw(self.screen, self.camera)
        self._draw_hud()

        if   self.state == self.GAMEOVER: self._draw_gameover()
        elif self.state == self.WIN:      self._draw_win()

        pygame.display.flip()

    # ── game loop ─────────────────────────────────────────────────────────────
    def run(self):
        while True:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(FPS)


if __name__ == "__main__":
    Game().run()
